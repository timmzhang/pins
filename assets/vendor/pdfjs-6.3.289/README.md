# PDF.js 6.3.289

Source: https://registry.npmjs.org/pdfjs-dist/-/pdfjs-dist-6.3.289.tgz

License: Apache-2.0, plus the notices shipped with CMaps, fonts and WASM.

Integrity: `sha512-ZHjSVpDa3D6izMq8/04lvkhkATUmL9px6ChPaXc1k6nU2Mrhlg1/7F0bdUqCwUjw3NsPTfPZsMDUU6ZIcRaeQw==`

Includes the display API, worker, viewer components and local rendering resources.
The original viewer CSS is wrapped in `.doc-pdf-container { ... }` and `:root` is replaced with `&` to keep all styles within the Pins reader. Other files are unmodified. PDF scripting is not enabled.

Additional license texts retained by Pins for the bundled QuickJS WASM files:
- `wasm/LICENSE_PDFJS_QUICKJS`: https://github.com/mozilla/pdf.js.quickjs/blob/e2c5bfc8194b16f5973eea5e4e025b67be3c1015/LICENSE
- `wasm/LICENSE_QUICKJS`: https://github.com/bellard/quickjs/blob/3d5e064e9dd67c70f7962836505a7fa067bf0a4e/LICENSE
The engine revision is the build pin in that wrapper repository's Dockerfile.
These notices supplement the upstream npm archive; the WASM binaries are unchanged.
