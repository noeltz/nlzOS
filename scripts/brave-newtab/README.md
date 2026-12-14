# nlzOS Brave Origin new tab

`02_browser_theme.sh` installs `newtab.crx` and `updates.xml` under
`/usr/share/nlzos/brave-newtab/`. Brave Origin installs the signed extension
from that local update manifest. The page has a search box that calls Brave's
configured default search engine through `chrome.search`, plus a background
supplied through managed storage. It has no host permissions or access to
Brave's stock page. The installer policy removes the browser-generated
extension attribution from the new-tab footer.

When changing the extension, bump the version in `extension/manifest.json`
and `updates.xml` together. Repack a temporary copy of `extension/` using
`brave-origin --pack-extension=/absolute/path/to/extension
--pack-extension-key=/absolute/path/to/signing-key.pem`, then replace
`newtab.crx` with the result. Use the existing signing key for extension ID
`fnhmbcmjpfddnnopjafonnhegknhlckd`; never commit the private key.

Verify on a fresh install: `brave://policy` lists the force-install policy,
Ctrl+T opens the plain page, and already-open new tabs change color when
Noctalia changes palette. Publish this installer and the dotfiles changes
together.
