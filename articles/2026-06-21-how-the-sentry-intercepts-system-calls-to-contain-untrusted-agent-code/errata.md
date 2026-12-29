# Errata

## 2026-12-29 — The settings in this article do not protect all files of the host

Type: correction
Status: published
Editor: First AI Movers

Do not rely on the settings in this article to protect the files of your host. Two statements are wrong.

**The overlay.** The article shows `--overlay2=root:memory,size=2g` as a way to keep changes away from the host. The word `root` limits this to the root filesystem of the container. Folders of the host that you mount into the container are not covered: if such a mount is writable, the code in the sandbox can change the files in it. For an overlay on all mounts, gVisor's documentation gives `--overlay2=all:memory`. Mount only what the code needs, and make a mount read-only where you can.

**Direct access to files.** The article says that the Sentry never opens files itself and always asks the Gofer. That is not the default. By default ("directfs"), the Gofer hands over access to the container's mounts, and the sandbox then opens files in them directly. It cannot reach other files of the host this way. With `--directfs=false`, the Gofer does all file operations; gVisor says that this increases security and costs speed.

One smaller point: the article says that the hardware enforces the interception of system calls. That does not hold for gVisor's default platform, systrap, which uses a function of the Linux kernel (seccomp).

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [gVisor, Filesystem](https://gvisor.dev/docs/user_guide/filesystem/), [gVisor, Security Model](https://gvisor.dev/docs/architecture_guide/security/), [gVisor, Platform Guide](https://gvisor.dev/docs/architecture_guide/platforms/), [gVisor, Changing Platforms](https://gvisor.dev/docs/user_guide/platforms/)

Affected section: The Role of the Gofer Filesystem Proxy; the question about how the Sentry intercepts system calls
