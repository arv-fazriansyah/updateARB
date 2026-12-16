#!/usr/bin/env python3
"""Build arb-source.zip from ARB 2027 folder in updateARB repo (uses local checkout)."""
import zipfile, hashlib, json, datetime, pathlib, sys, os, shutil


# ====== KONFIG ======
YEAR = 2027
ARB_FOLDER = f'ARB {YEAR}'
COMPRESS_LEVEL = 9
OUT_DIR = pathlib.Path('dist')
OUT_ZIP = OUT_DIR / 'arb-source.zip'
OUT_JSON = OUT_DIR / 'source.json'
# ====================


def build_zip(source_dir, out_zip, compress_level=9):
    files = []
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_zip, 'w', zipfile.ZIP_DEFLATED, compresslevel=compress_level) as zout:
        for p in sorted(source_dir.rglob('*')):
            if not p.is_file():
                continue
            arc = p.relative_to(source_dir).as_posix()
            data = p.read_bytes()
            zout.writestr(arc, data)
            files.append({
                'path': arc,
                'size': len(data),
                'sha256': hashlib.sha256(data).hexdigest(),
            })
    return files


def write_manifest(files, zip_bytes, branch, version):
    built_at = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    meta = {
        'folder': ARB_FOLDER,
        'repo': 'arv-fazriansyah/updateARB',
        'branch': branch,
        'version': version,
        'built': built_at,
        'zip_bytes': zip_bytes,
        'files': files,
    }
    OUT_JSON.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding='utf-8')
    return built_at


def main():
    # Baca dari local checkout (actions/checkout@v4 sudah clone repo)
    # Branch dari env GITHUB_REF (refs/heads/main -> main)
    branch = os.environ.get('GITHUB_REF', 'refs/heads/main').split('/')[-1]
    if branch not in ('main', 'master'):
        branch = 'main'  # fallback

    # Version: pakai GitHub run number (increment tiap workflow run)
    # Format: v{run_number} (contoh: v42)
    run_number = os.environ.get('GITHUB_RUN_NUMBER', '0')
    version = f'v{run_number}'

    source_dir = pathlib.Path.cwd() / ARB_FOLDER
    if not source_dir.is_dir():
        # Fallback: cari di parent (monorepo style)
        alt = pathlib.Path.cwd().parent / ARB_FOLDER
        if alt.is_dir():
            source_dir = alt
        else:
            raise RuntimeError(f'Folder "{ARB_FOLDER}" tidak ditemukan di {pathlib.Path.cwd()}')

    print(f'Source: {source_dir} (branch: {branch}, version: {version})')

    files = build_zip(source_dir, OUT_ZIP, COMPRESS_LEVEL)
    zip_bytes = OUT_ZIP.stat().st_size
    built_at = write_manifest(files, zip_bytes, branch, version)

    print(f'Done: {OUT_ZIP.name} ({len(files)} files, {zip_bytes:,} bytes)')
    print(f'Manifest: {OUT_JSON.name}')

    # Output untuk GitHub Actions step outputs
    print(f'BUILT_AT={built_at}')
    print(f'BRANCH={branch}')
    print(f'VERSION={version}')
    return 0


if __name__ == '__main__':
    import zipfile, json
    sys.exit(main())