# Publishing the extension

Nothing here has been done yet.

## The extension ID

Chrome lets only the listed extension IDs start the ADHTab host. Loaded unpacked, the ID comes from
`key` in `browser/extension/manifest.json`: `hkomoddnldnnhpnedeeahklolipoedbh` (unpacked; the Chrome Web Store build is `dppbenddlmmfdmgbpmommhmmpihfccpi`), the same on every computer.
The matching private key was discarded; it is not needed to load the extension.

The Chrome Web Store assigns its own ID on the first upload:

1. Run `promo/package-extension.sh`. It zips `browser/extension/` without `key`.
2. Upload it as a draft. The dashboard shows the new ID.
3. Add that ID to `EXTENSION_IDS` in `bin/adhtab`, and keep the old one so unpacked copies still work.
4. Release the plugin **before** the listing goes public. People who already installed it choose
   **Connect Chrome** again, or run `adhtab install`.
5. A profile must not have both copies, or it shows up twice.

To try a store draft before step 3: `adhtab install --extension-id <ID>`.

## The listing

- Images: `promo/out/` has four 1280×800 screenshots, the 440×280 small tile and the 1400×560 marquee.
- Privacy policy: https://atomosdovini.github.io/omarchy-adhtab/privacy.html

- Single purpose: list open tabs in the Omarchy desktop panel and switch to them.
- Permission reasons: the table in the README.
- Data use: titles and hostnames are handled on the computer only. Nothing is sent or sold.
- Say clearly that it needs Linux, Omarchy and the plugin. Alone it does nothing.

## Omarchy

`omarchy plugin validate .` must pass, and `preview.png` stays at the root.
