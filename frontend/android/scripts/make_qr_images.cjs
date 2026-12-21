// Renders the decoder test's QR images with bwip-js, as the console draws them. Run from the repo root:
//   NODE_PATH=frontend/console/node_modules node frontend/android/scripts/make_qr_images.cjs \
//     frontend/android/app/src/androidTest/assets/qr
const bwip = require('bwip-js')
const fs = require('fs')
const out = process.argv[2]
const items = [
  ['enroll_lan.png', 'rt-enroll:1:http://192.168.7.2:8090:ABCD1234', 4],
  ['enroll_https_small.png', 'rt-enroll:1:https://ops.example:7K3M9QXZ', 2],
  ['other_url.png', 'https://example.com/not-routers', 4],
]
;(async () => {
  for (const [name, text, scale] of items) {
    const png = await bwip.toBuffer({ bcid: 'qrcode', text, scale, padding: 4, backgroundcolor: 'FFFFFF' })
    fs.writeFileSync(`${out}/${name}`, png)
  }
})()
