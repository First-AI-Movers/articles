# Test: do the hook examples do what the article says?

`examples.py` holds the examples from the article in short form (`OLD`) and the new ones (`NEW`). `run_test.py` runs the new ones in dummy projects.

Tested on 27 December 2026 with Claude Code 2.1.358 on Linux, ESLint, Prettier, Black and pytest. One run on one system.

| New example | Result |
|---|---|
| lint after a write | the remaining error reached Claude |
| format after a write | JavaScript, JSON and Python files were formatted, the JSON file stayed valid, a text file did not change |
| lint and format in one hook | both ran, and the error reached Claude |
| tests after a change | the whole message of the failed test reached Claude |
| format with `--ignore-unknown` | no error for a shell script |
| Slack message | a local receiver got the name of the project (tested separately) |

A second reader found three mistakes in earlier versions of our new examples. The test hook looked for `tests/` in the current folder, so it reported a false error after `cd src`; it now goes to the folder of the project first. `echo` can cut a message in the shell that Debian and Ubuntu use, so the test example uses `printf`. Black changes every file that you name, so each tool now gets only its own files.
