<p align="center">
  <img src="docs/followlens.svg" width="76" alt="">
</p>
<h1 align="center">FollowLens</h1>
<p align="center">Compare who follows you with who you follow. Check your Close Friends and the follow requests you sent that are still waiting for an answer.</p>
<p align="center">
  <a href="https://github.com/guilhermehenn/FollowLens/releases/latest"><img src="https://img.shields.io/github/v/release/guilhermehenn/FollowLens?label=version" alt="Latest version"></a>
  <a href="https://github.com/guilhermehenn/FollowLens/actions/workflows/tests.yml"><img src="https://github.com/guilhermehenn/FollowLens/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT license"></a>
</p>
<p align="center">Python 3.10+ · Windows 10 and 11 · macOS · Linux</p>
<p align="center"><b>English</b> · <a href="README.pt-BR.md">Português</a></p>

FollowLens reads your Instagram data export on your own computer and builds a single HTML file. You can search it, sort it and open each profile in a new tab. It works without a login, password or token, and without third-party Python packages. The program's interface and usage guide are in Brazilian Portuguese.

**[Download the latest version](https://github.com/guilhermehenn/FollowLens/releases/latest)** · Under **Assets**, pick `FollowLens-X.Y.Z.zip` to use the program. The **Source code** files contain the project for development.

![FollowLens demo report with the four lists and the profile search](docs/relatorio.png)

[Full-size report](docs/relatorio.png) · [Full-size terminal menu](docs/terminal.png)

## Get started in three steps

1. Install [Python 3.10 or newer](https://www.python.org/downloads/). Extract the FollowLens package and keep your Instagram export as a ZIP, with the lists in **JSON** format.
2. Open the launcher for your system and press **Enter** to pick the ZIP. To try the interface with made-up data, type **4** and press **Enter**.
3. Check the summary and press **Enter** to open the HTML. Press **R** for another analysis or **0** to quit.

| System | Launcher |
| --- | --- |
| Windows 10 and 11 | Double-click `FollowLens.bat` or drag the ZIP onto it. |
| macOS | Open `FollowLens.command`. In Terminal, run `sh FollowLens.command`. |
| Linux | In the FollowLens folder, run `sh FollowLens.sh`. |

<p align="center">
  <img src="docs/terminal.png" width="720" alt="Terminal menu with options to pick a ZIP, a folder or a path, or open the demo">
</p>

Type **?** to see how to prepare your data. Already extracted the export? Choose **2** to pick a folder. The file picker uses your system's own file window and starts in Downloads. **If it doesn't show up**, look for it in the taskbar or the Dock, or press **Enter** in the terminal to close it and type the path. You can also drag the ZIP or the folder onto the terminal window. The report is saved next to the ZIP or inside the analyzed folder, and new copies get a number in their name. If that folder can't be written to, the report goes to Downloads.

## Reading the report

| List (as shown in the app) | What FollowLens shows |
| --- | --- |
| Me seguem, mas não sigo | Followers you don't follow back. |
| Sigo, mas não me seguem | Accounts you follow that don't follow you back. |
| Melhores Amigos | Your Close Friends list, as set on Instagram. |
| Pendentes de seguir | Follow requests you sent that were still waiting for an answer on the export date. |

The report shows your account as it was when you exported it. If the folder or ZIP name doesn't include the date, the header shows **Gerado em** (generated on) with the date the HTML was created. When you request the export, choose **All time** and include all four lists. A missing list shows a dash, an empty list shows zero, and a partial result gets an asterisk. Comparing followers with the accounts you follow needs both lists.

On the page, press **/** to search and **Esc** to clear the search. The arrow keys switch lists when a list tab has focus. The search only looks at the active list. Each tab keeps its search, sort order, page and page size while the report is open, and the browser's Back button returns to the previous tab. Pages start with 25 profiles. For large lists, use the pages instead of the **Todos** (All) option. The theme follows your system and can be changed in the header.

## Command line

On Windows, use `py -3` instead of `python3`. Run the commands in this project's folder.

```sh
python3 followlens.py --demo --abrir
python3 followlens.py "instagram.zip" --abrir
python3 followlens.py "extracted folder" -o "my connections.html"
python3 followlens.py --ajuda
```

When input or output is redirected, pass the path of the ZIP or folder as an argument, or use `--demo`. Times use UTC−03:00 by default. To use your computer's time zone, pass `--fuso=local`. Use `--sem-cor` to turn off colors or `--simples` for a plain-text interface. The [usage guide](docs/USO.md) (in Portuguese) covers every option, the reading limits and troubleshooting.

## Privacy

FollowLens opens only the lists it needs inside the ZIP. Reading the export and building the HTML work offline. The page includes its own styles, fonts and JavaScript. With JavaScript turned off, the lists are still available in a simplified version. Clicking **Ver perfil** (View profile), or a username in the simplified list, opens Instagram in your browser.

**Keep the ZIP and the report out of any repository.** Even when the search shows a single profile, the HTML file and its printout contain every profile from the four available lists. The images in this README come from the demo, which turns off profile links.

## Development

```sh
python3 -I -B -m unittest discover -s tests -v
python3 -I -B tools/build.py
python3 dist/followlens.py --versao
```

The code is in [src/followlens](src/followlens). The [build script](tools/build.py) bundles the modules and interface files into `dist/followlens.py` and builds a portable ZIP with a SHA-256 checksum file. The portable package contains the three launchers, the usage guide and the licenses. Pushing a `vX.Y.Z` tag builds the package on GitHub Actions, adds a build provenance attestation and opens a draft release.

- [Contributing and testing](CONTRIBUTING.md)
- [Privacy and reporting vulnerabilities](SECURITY.md)
- [Changelog](CHANGELOG.md) (in Portuguese)

## License

FollowLens is released under the [MIT License](LICENSE). The Inter font is distributed under the [SIL Open Font License 1.1](src/followlens/web/Inter-OFL.txt), which applies to the font files.

FollowLens is an independent project and is not affiliated with Meta or Instagram.
