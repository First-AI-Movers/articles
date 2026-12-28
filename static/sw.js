/**
 * Service Worker for First AI Movers Article Archive.
 *
 * Strategy:
 * - Precache: app shell, core CSS/JS/fonts, key JSON feeds.
 * - Network first: pages, CSS, JS and the JSON/text feeds. All of these change under
 *   an unchanged URL, so a cached copy never wins while the network answers. It is
 *   used when the network fails, reports a server error or takes longer than
 *   NETWORK_WAIT_MS.
 * - Cache first: fonts and images, which do not change under the same URL.
 * - Never store: the workflow assessment, which promises to leave nothing on the
 *   device; and a page that is gone (404 or 410) loses its stored copy.
 * - Never cache: Giscus, external canonical pages, cross-origin.
 *
 * Cache version is derived from CACHE_REVISION and the precache URL list. Raise
 * CACHE_REVISION to drop every visitor's cached copies, for example after an
 * image or font changed under the same URL.
 */

const CACHE_REVISION = "4";
const NETWORK_WAIT_MS = 3000;

const PRECACHE_URLS = [
  "/",
  "/topics/",
  "/about/",
  "/offline/",
  "/style.css",
  "/search.js",
  "/pwa.js",
  "/manifest.webmanifest",
  "/index.json",
  "/feed.json",
  "/llms.txt",
  "/fonts/inter/Inter-Regular.woff2",
  "/fonts/inter/Inter-SemiBold.woff2",
  "/fonts/inter/Inter-Bold.woff2",
  "/fonts/jetbrains-mono/JetBrainsMono-Regular.woff2",
  "/fonts/jetbrains-mono/JetBrainsMono-SemiBold.woff2",
  "/fonts/jetbrains-mono/JetBrainsMono-Bold.woff2",
  "/icons/icon-192.png",
  "/icons/icon-512.png",
];

function _cacheVersion() {
  // Deterministic version from the revision and the precache list
  let hash = 0;
  for (const url of [CACHE_REVISION].concat(PRECACHE_URLS)) {
    for (let i = 0; i < url.length; i++) {
      hash = ((hash << 5) - hash + url.charCodeAt(i)) | 0;
    }
  }
  return "faim-sw-v" + Math.abs(hash).toString(36);
}

const CACHE_VERSION = _cacheVersion();
const PRECACHE = CACHE_VERSION + "-precache";
const RUNTIME = CACHE_VERSION + "-runtime";

self.addEventListener("install", function (event) {
  event.waitUntil(
    caches
      .open(PRECACHE)
      .then(function (cache) {
        // "reload" goes past the browser's own HTTP cache: the host lets it keep a page for ten
        // minutes, and an old copy from there would be stored as the new one.
        return cache.addAll(
          PRECACHE_URLS.map(function (url) {
            return new Request(url, { cache: "reload" });
          })
        );
      })
      .then(function () {
        return self.skipWaiting();
      })
  );
});

self.addEventListener("activate", function (event) {
  event.waitUntil(
    caches
      .keys()
      .then(function (cacheNames) {
        return Promise.all(
          cacheNames
            .filter(function (name) {
              return name.startsWith("faim-sw-v") && name !== PRECACHE && name !== RUNTIME;
            })
            .map(function (name) {
              return caches.delete(name);
            })
        );
      })
      .then(function () {
        return self.clients.claim();
      })
  );
});

function _shouldNeverCache(request) {
  const url = new URL(request.url);

  // Never cache cross-origin
  if (url.origin !== self.location.origin) {
    return true;
  }

  // Never cache Giscus (if enabled)
  if (url.pathname.includes("giscus") || url.hostname.includes("giscus")) {
    return true;
  }

  // Never cache MCP server endpoint
  if (url.pathname.startsWith("/mcp")) {
    return true;
  }

  return false;
}

function _isNavigationRequest(request) {
  return request.mode === "navigate";
}

function _isUnchangingAsset(request) {
  const dest = request.destination;
  return dest === "font" || dest === "image";
}

function _isCodeOrStyle(request) {
  const dest = request.destination;
  return dest === "style" || dest === "script";
}

function _isDataFeed(request) {
  const url = new URL(request.url);
  return (
    url.pathname === "/index.json" ||
    url.pathname === "/feed.json" ||
    url.pathname === "/llms.txt" ||
    url.pathname === "/llms-full.txt" ||
    url.pathname === "/llms-recent.txt"
  );
}

function _leavesNoTrace(request) {
  // /assess/ and its translations tell the visitor that nothing is stored.
  return /^\/(?:[a-z]{2}\/)?assess(?:\/|\.js$)/.test(new URL(request.url).pathname);
}

function _isWebPage(response) {
  return (response.headers.get("Content-Type") || "").startsWith("text/html");
}

function _remember(request, response) {
  if (_leavesNoTrace(request)) {
    return Promise.resolve();
  }
  let work;
  if (response.status === 404 || response.status === 410) {
    work = Promise.all(
      [PRECACHE, RUNTIME].map(function (name) {
        return caches.open(name).then(function (cache) {
          // Read and delete match alike: a campaign link must not leave a copy of a page that is gone.
          return cache.delete(request, { ignoreSearch: _isNavigationRequest(request) });
        });
      })
    );
  } else if (response.ok && (!_isNavigationRequest(request) || _isWebPage(response))) {
    // A PDF or video opened from a link is a navigation too, and is too large to keep.
    const clone = response.clone();
    work = caches.open(RUNTIME).then(function (cache) {
      return cache.put(request, clone);
    });
  }
  return Promise.resolve(work).catch(function () {
    // A full or blocked cache must not cost the visitor the page.
  });
}

function _storedCopy(request) {
  // A page opened from a campaign link (?utm_source=...) is the same page.
  const options = { ignoreSearch: _isNavigationRequest(request) };
  // The runtime copy is newer than the one stored at install time.
  return caches.open(RUNTIME).then(function (runtime) {
    return runtime.match(request, options).then(function (stored) {
      return stored || caches.match(request, options);
    });
  });
}

function _networkFirst(event, offlineFallback) {
  const request = event.request;
  // "no-cache" asks the server whether the browser's copy is still current (mostly a short 304),
  // so a returning reader never gets a page that has been replaced.
  const network = fetch(request, { cache: "no-cache" }).then(function (response) {
    event.waitUntil(_remember(request, response));
    return response;
  });
  // Keeps the worker alive so that a late answer still refreshes the stored copy.
  event.waitUntil(network.catch(function () {}));

  const usable = network.then(function (response) {
    if (response.status < 500) {
      return response;
    }
    return _storedCopy(request).then(function (stored) {
      return stored || response;
    });
  });
  const failed = usable.catch(function (error) {
    return _storedCopy(request).then(function (stored) {
      if (stored) {
        return stored;
      }
      if (offlineFallback) {
        return caches.match(offlineFallback);
      }
      throw error;
    });
  });
  const slow = new Promise(function (resolve) {
    setTimeout(resolve, NETWORK_WAIT_MS);
  }).then(function () {
    return _storedCopy(request).then(function (stored) {
      return stored || failed;
    });
  });
  event.respondWith(Promise.race([failed, slow]));
}

self.addEventListener("fetch", function (event) {
  const request = event.request;

  if (request.method !== "GET" || _shouldNeverCache(request)) {
    return;
  }

  if (_isNavigationRequest(request)) {
    _networkFirst(event, "/offline/");
    return;
  }

  if (_isCodeOrStyle(request) || _isDataFeed(request)) {
    _networkFirst(event, null);
    return;
  }

  if (_isUnchangingAsset(request)) {
    event.respondWith(
      caches.match(request).then(function (cached) {
        if (cached) {
          return cached;
        }
        return fetch(request).then(function (response) {
          event.waitUntil(_remember(request, response));
          return response;
        });
      })
    );
    return;
  }

  // Default: network only
});
