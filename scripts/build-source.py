#!/usr/bin/env python3
"""Build arb-source.zip from ARB 2027 folder in updateARB repo.
Mirip logika desktop update_arb_gui.pyw -> ensure_source(): download archive zip dengan fallback branch."""
import zipfile, hashlib, json, datetime, pathlib, sys, os, shutil, tempfile, urllib.request


# ====== KONFIG ======
YEAR = 2027
ARB_FOLDER = f'ARB {YEAR}'
GITHUB_REPO = 'arv-fazriansyah/updateARB'
GITHUB_BRANCHES = ['main', 'master']  # fallback sama seperti desktop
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
        'repo': GITHUB_REPO,
        'branch': branch,
        'version': version,
        'built': built_at,
        'zip_bytes': zip_bytes,
        'files': files,
    }
    OUT_JSON.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding='utf-8')
    return built_at


def download_archive(url, dest):
    """Unduh archive zip dari GitHub (mirip desktop ensure_source)."""
    try:
        urllib.request.urlretrieve(url, dest)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'HTTP {e.code}: {e.reason}')
    except urllib.error.URLError as e:
        raise RuntimeError(f'Network error: {e.reason}')


def extract_archive(zip_path, extract_dir):
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(extract_dir)
    roots = [p for p in extract_dir.iterdir() if p.is_dir()]
    if not roots:
        raise RuntimeError('No root directory found in archive')
    return roots[0]


def current_branch():
    """Ambil nama branch dari GITHUB_REF (refs/heads/main -> main)."""
    ref = os.environ.get('GITHUB_REF', '')
    if ref.startswith('refs/heads/'):
        return ref[len('refs/heads/'):]
    return 'main'


def fetch_source_dir():
    """Ambil folder ARB 2027 dari sumber terbaru.

    Prioritas 1: local checkout (actions/checkout@v4) -> DIJAMIN commit yang
    trigger workflow, tanpa cache. Ini yang dipakai di GitHub Actions supaya
    build SELALU dari file terbaru.

    Prioritas 2: download archive zip dari GitHub (fallback untuk run manual
    di luar Actions). Archive punya CDN cache, jadi hanya dipakai kalau tidak
    ada local checkout.
    """
    # 1) Local checkout (paling akurat, tidak ada cache)
    local = pathlib.Path.cwd() / ARB_FOLDER
    if local.is_dir():
        return local, current_branch()

    # 2) Fallback: download archive zip dengan fallback branch (main -> master)
    for branch in GITHUB_BRANCHES:
        url = f'https://github.com/{GITHUB_REPO}/archive/refs/heads/{branch}.zip'
        with tempfile.TemporaryDirectory(prefix='arb-src-') as td:
            td_path = pathlib.Path(td)
            zip_path = td_path / 'repo.zip'
            try:
                download_archive(url, zip_path)
                repo_root = extract_archive(zip_path, td_path)
                src_folder = repo_root / ARB_FOLDER
                if not src_folder.is_dir():
                    continue
                # Copy ke persistent location agar tidak dihapus saat temp dir cleanup
                persistent = pathlib.Path(tempfile.mkdtemp(prefix='arb-persist-')) / ARB_FOLDER
                shutil.copytree(src_folder, persistent)
                return persistent, branch
            except Exception:
                continue
    raise RuntimeError(f'Folder "{ARB_FOLDER}" tidak ditemukan & gagal unduh archive (main & master)')


def main():
    # Version: pakai GitHub run number (increment tiap workflow run)
    run_number = os.environ.get('GITHUB_RUN_NUMBER', '0')
    version = f'v{run_number}'

    # Fetch source dari GitHub archive (mirip desktop)
    source_dir, used_branch = fetch_source_dir()
    print(f'Source: {source_dir} (branch: {used_branch}, version: {version})')

    files = build_zip(source_dir, OUT_ZIP, COMPRESS_LEVEL)
    zip_bytes = OUT_ZIP.stat().st_size
    built_at = write_manifest(files, zip_bytes, used_branch, version)

    print(f'Done: {OUT_ZIP.name} ({len(files)} files, {zip_bytes:,} bytes)')
    print(f'Manifest: {OUT_JSON.name}')

    # Output untuk GitHub Actions step outputs
    print(f'BUILT_AT={built_at}')
    print(f'BRANCH={used_branch}')
    print(f'VERSION={version}')
    return 0


if __name__ == '__main__':
    import zipfile, json
    sys.exit(main())