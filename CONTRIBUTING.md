# Contributing to FollowLens

To report a bug, note your operating system, Python version and FollowLens version, and the steps to reproduce it with made-up data. If the problem could expose personal data, read [SECURITY.md](SECURITY.md) first. Issues and pull requests in English or Portuguese are welcome.

## Development environment

Use Python 3.10 or newer. The generator, the Python tests and the portable build use only the standard library. On Windows, replace `python3` with `py -3`.

```sh
python3 followlens.py --demo --abrir
python3 -I -B -m unittest discover -s tests -v
python3 -I -B tools/build.py
```

To run the tests again against the portable script on Linux or macOS, run this from the project root:

```sh
FOLLOWLENS_SCRIPT=dist/followlens.py python3 -I -B -m unittest discover -s tests -v
```

In PowerShell, use these commands:

```powershell
$env:FOLLOWLENS_SCRIPT = "dist/followlens.py"
py -3 -I -B -m unittest discover -s tests -v
Remove-Item Env:FOLLOWLENS_SCRIPT
```

The build command checks the seven files and the ZIP permissions before writing the SHA-256 checksum. To check a downloaded copy against the source code of the same version, run `python3 -I -B tools/build.py --verificar "path/FollowLens-X.Y.Z.zip"`. Packages built by the release workflow can also be checked with `gh attestation verify FollowLens-X.Y.Z.zip -R guilhermehenn/FollowLens`. The checker compares the file contents without extracting or running them. Also use the published SHA-256 to check the bytes of the whole ZIP.

GitHub Actions runs both test suites on Linux, macOS and Windows with Python 3.10 and 3.14. Tests that only apply to one system are marked as skipped on the others. The workflow runs on changes to `main`, tags starting with `v`, pull requests and manual runs. The actions are pinned to a commit. Review Dependabot's weekly pull requests before merging them.

The tests use made-up data, and none of them asks you to pick a personal export. To check the no-input mode on its own, run `python3 -I -B -X utf8 -m unittest discover -s tests -p test_cli.py -k entrada -v`. Calls without a source must exit with code 2 when input or output is redirected. On Windows, NUL may report `isatty()` as true, so the detection confirms the console with [GetConsoleMode](https://learn.microsoft.com/en-us/windows/console/getconsolemode). See the [Python documentation on stdin](https://docs.python.org/3/library/sys.html#sys.stdin).

## Performance and interface

The benchmark uses a temporary made-up export. The time covers a full Python run up to writing the HTML. Building the test ZIP is not measured. To compare two versions in the same environment, pass the paths of both scripts at the end of the command.

```sh
python3 -I -B tools/benchmark.py --perfis 50000 --repeticoes 5
```

The optional interface test uses Node.js and Playwright Core. Version 1.66.1 of Playwright Core was used in the last review. The released program needs neither of them, so install them only in your development environment.

```sh
npm install --no-save --package-lock=false --ignore-scripts playwright-core@1.66.1
npx playwright-core install firefox webkit
node tests/browser.cjs firefox webkit
```

The test creates throwaway data, blocks HTTP connection attempts and checks printing, the no-JavaScript mode, the keyboard, the filters and widths from 320 to 1440 px. Set `FOLLOWLENS_LARGE=1` to include the report with 200,000 profiles and check the counters at the interface breakpoints. The `PYTHON`, `FOLLOWLENS_SCRIPT` and `BROWSER_PATH` variables choose the Python, the generator and the executable of a single browser.

## Where to change things

| Path | Responsibility |
| --- | --- |
| `followlens.py` | Runs from the source code, without installing. |
| `src/followlens/cli.py` and `terminal.py` | Arguments, menu, messages and terminal output. |
| `src/followlens/picker.py` | Native file and folder pickers, run in a separate process: `osascript` on macOS, zenity or kdialog on Linux and Tk everywhere else. |
| `src/followlens/reader.py` | Finding and selectively reading the ZIP or folder, JSON and limits. |
| `src/followlens/profiles.py` | Normalizing usernames, labels, names and dates. |
| `src/followlens/model.py` | Types, list comparison, counts and partial-result flags. |
| `src/followlens/report.py` and `web/` | Writing the report, markup, CSS, JavaScript and fonts. |
| `src/followlens/demo.py` | Made-up data used in the demo. |
| `tests/` | End-to-end tests with temporary files. |
| `tools/benchmark.py` | Made-up data generation and CLI timing. |
| `tools/build.py` | Builds the portable package from an explicit list of files. Also prints the version (`--versao`) and the release notes (`--notas`). |
| `tools/testar_seletor.py` | Manual check of the file picker on the current system. |

Edit the files in `src/`. The build writes the current version's files to `dist/`. When you change `ReportRow`, also check how `web/report.js` reads the tuples and the no-JavaScript list. When you add modules or resources, update the list of entries in `tools/build.py`. For a new version, update the version in `src/followlens/__init__.py`, the version tests, the title of `docs/USO.md`, the screenshots and the changelog.

The interface, the usage guide and the changelog are written in Brazilian Portuguese. Keep new interface text in Portuguese.

## File picker

The picker never runs inside the FollowLens process. A window hidden behind the terminal used to make the program look frozen, and Ctrl+C could not reach it. Now the terminal waits in short steps, so **Enter** closes the picker and asks for the path. A path typed or dragged into the terminal while the picker is open is used directly. On macOS and Linux, Ctrl+C works too; on Windows, cmd.exe would also ask to end the batch job, so the interface only mentions Enter. The unit tests in `tests/test_seletor.py` use fake dialogs and never open a window.

Before a release, open the picker on each system you can reach. Check that the window appears in front of the terminal, that cancelling returns to the menu and that pressing Enter in the terminal closes it:

```sh
python3 tools/testar_seletor.py 4
```

On Linux there is also an end-to-end test with real windows. It needs an X session (Xvfb works), `xdotool`, `xclip`, `zenity`, `kdialog`, `python3-tk` and `pexpect`. The instructions are at the top of `tests/seletor_linux.py`.

## Releases

1. Update the version in `src/followlens/__init__.py`, the version tests, the title of `docs/USO.md`, the screenshots and `CHANGELOG.md`.
2. Merge into `main` and wait for the tests on the three systems.
3. Create and push an annotated tag such as `v1.1.6`. The **Rascunho da versão** workflow runs both test suites on the three systems, checks that the tag matches the code, builds and verifies the ZIP, adds a provenance attestation and opens a draft release with the changelog notes. Only the last job can write to the repository.
4. Review the draft on the **Releases** page and publish it.

## Before opening a pull request

- Use made-up profiles in examples, tests and screenshots.
- Run the tests on both builds. If you change the interface, check a narrow screen, a wide one, keyboard navigation and the light and dark themes.
- In demo mode, check the four tabs, search, sorting and pagination. For terminal changes, also check `--simples` and `--sem-cor`.
- Review what goes into Git. Run `git diff --cached --check` and `git diff --cached --stat` before committing.
