"""Each page may load pictures only from this site and from the hosts of its own text."""

import re

import pytest
from jinja2 import Environment, FileSystemLoader

import rebuild_local as m


@pytest.mark.parametrize("text, hosts", [
    ('<p><img alt="a > b" src="https://Miro.medium.com/1.png" /></p>', ["https://miro.medium.com"]),
    ("<img src='https://b.example/1.png'><img src='https://a.example?x=1'>", ["https://a.example", "https://b.example"]),
    ('<img srcset="https://a.example/1.png 1x, https://b.example/2.png 2x">', ["https://a.example", "https://b.example"]),
    ('<video poster="https://a.example/1.png"></video>', ["https://a.example"]),
    ('<img src="../own.png"><img src="data:image/png;base64,AA"><img src="http://a.example/1.png">', []),
    ('<a href="https://a.example/1.png">a</a> https://b.example/2.png', []),
    ('<img src="https://a.example;script-src *">', []),
    ('<img src="https://user@a.example/1.png"><img src="https://*/1.png">', []),
    (None, []),
])
def test_the_hosts_are_those_of_the_pictures(text, hosts):
    assert m._picture_hosts(text) == hosts


@pytest.mark.parametrize("hosts, allowed", [
    ([], ["'self'", "data:"]),
    (["https://a.example", "https://b.example"], ["'self'", "data:", "https://a.example", "https://b.example"]),
])
def test_the_policy_names_these_hosts_and_no_other(hosts, allowed):
    env = Environment(loader=FileSystemLoader(m.TEMPLATE_DIR), autoescape=True)
    html = env.get_template("partials/page_policy.html.j2").render(picture_hosts=hosts)
    policy = re.search(r'Content-Security-Policy" content="([^"]+)"', html).group(1)
    assert next(d.split()[1:] for d in policy.split(";") if d.split()[0] == "img-src") == allowed
