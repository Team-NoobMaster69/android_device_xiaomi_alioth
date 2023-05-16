# SPDX-License-Identifier: Apache-2.0

"""Store the APKs over 50 MB in parts, as GitHub rejects files over 100 MB.

The apps are joined while the makefiles are generated and split afterwards.
A genrule joins them again at build time.
"""

from pathlib import Path

PART_SIZE = 48 * 1024 * 1024
MAX_SIZE = 50 * 1000 * 1000


def join_apks(vendor_path: str):
    for first in Path(vendor_path, 'proprietary').rglob('*.apk.part00'):
        apk = first.with_suffix('')
        parts = sorted(apk.parent.glob(f'{apk.name}.part*'))
        with open(apk, 'wb') as out:
            for part in parts:
                out.write(part.read_bytes())
        for part in parts:
            part.unlink()


def split_apks(vendor_path: str):
    bp_path = Path(vendor_path, 'Android.bp')
    bp = bp_path.read_text()

    for apk in sorted(Path(vendor_path, 'proprietary').rglob('*.apk')):
        if apk.stat().st_size <= MAX_SIZE:
            continue

        data = apk.read_bytes()
        rel_path = apk.relative_to(vendor_path)
        parts = [
            f'{rel_path}.part{i:02d}' for i in range(-(-len(data) // PART_SIZE))
        ]
        for i, part in enumerate(parts):
            Path(vendor_path, part).write_bytes(
                data[i * PART_SIZE : (i + 1) * PART_SIZE]
            )
        apk.unlink()

        name = f'{apk.stem}_apk'
        if f'name: "{name}"' in bp:
            continue

        bp = bp.replace(f'apk: "{rel_path}"', f'apk: ":{name}"')
        srcs = ''.join(f'        "{part}",\n' for part in parts)
        bp = bp.rstrip('\n') + (
            f'\n\ngenrule {{\n'
            f'    name: "{name}",\n'
            f'    srcs: [\n{srcs}    ],\n'
            f'    out: ["{apk.name}"],\n'
            f'    cmd: "cat $(in) > $(out)",\n'
            f'}}\n'
        )

    bp_path.write_text(bp)
