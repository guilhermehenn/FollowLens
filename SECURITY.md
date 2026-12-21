# Security and privacy

## Personal data

Your Instagram ZIP may include other account information besides the connection lists. Keep the export and the HTML report in a private folder, outside any repository. The report is a readable, unencrypted file. Anyone who gets a copy can see every list, including profiles hidden by filters. Printing the page, or saving it as a PDF from the browser, also includes every available profile.

The program reads JSON lists from one export at a time. Profile links are built only from validated usernames. The report embeds its local resources and only allows the JavaScript written by the generator itself. The demo uses made-up data and turns off external links.

## Supported versions

Only the [latest release](https://github.com/guilhermehenn/FollowLens/releases/latest) receives fixes.

## Reporting a vulnerability

Please use private reporting: open the **Security** tab and click **Report a vulnerability** ([direct link](https://github.com/guilhermehenn/FollowLens/security/advisories/new)). Only the maintainer sees the report. Please don't post exploit details in a public issue. Reports in English or Portuguese are welcome.

Include the FollowLens version, your operating system, the Python version, what happened and the impact. Use only made-up data to demonstrate the problem. Remove usernames, personal paths, codes, credentials and screenshots of a real account.

## Release files

The package contains the files listed in `tools/build.py`. Before sharing a build, check the list of files inside the ZIP and the results of both test runs. The `SHA256SUMS` file lets you check that the ZIP matches the build. Releases built by GitHub Actions also carry a build provenance attestation: run `gh attestation verify FollowLens-X.Y.Z.zip -R guilhermehenn/FollowLens` to confirm that the ZIP came from this repository's workflow.
