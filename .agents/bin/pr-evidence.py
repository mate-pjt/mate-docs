#!/usr/bin/env python3
"""문서 PR의 증거 manifest를 검사한다. 문서 저장소에는 화면이 없으므로 mode: unavailable만 받는다.

manifest는 현재 작업 key·HEAD·diff와 일치해야 하고, 대체 검증(문서 정책 검사 등)의 로그 파일과 hash를 담아야 한다.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def subject_digest(root):
    # diff 내용은 hash만 남긴다. untracked 파일은 내용을 읽지 않고 이름과 메타데이터만 넣는다.
    root = Path(root)
    h = hashlib.sha256()
    for domain, args in ((b'index\0', ['diff', '--cached', '--binary', 'HEAD']), (b'worktree\0', ['diff', '--binary'])):
        payload = subprocess.check_output(['git', '-C', str(root), *args])
        h.update(domain + str(len(payload)).encode() + b'\0' + payload)
    names = subprocess.check_output(['git', '-C', str(root), 'ls-files', '--others', '--exclude-standard', '-z']).split(b'\0')
    for name in sorted(filter(None, names)):
        if name.startswith(b'build/reports/'):
            continue
        st = (root / name.decode()).lstat()
        h.update(name + b'\0' + str((st.st_mode, st.st_size, st.st_mtime_ns)).encode())
    return h.hexdigest()


def validate(manifest, issue, head, root):
    data = json.loads(Path(manifest).read_text())
    if data.get('issue') != issue or data.get('head') != head:
        raise ValueError('evidence issue/HEAD does not match current work')
    if data.get('subject_sha256') != subject_digest(root):
        raise ValueError('evidence does not match current tracked diff/untracked metadata')
    if data.get('mode') != 'unavailable':
        raise ValueError('docs repo accepts only mode: unavailable')
    for key in ('environment', 'limitations', 'unavailable_reason'):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise ValueError('unavailable evidence requires ' + key)
    checks = data.get('alternative_validation')
    if not isinstance(checks, list) or not checks:
        raise ValueError('alternative validation records required')
    for check in checks:
        if not check.get('command') or check.get('result') not in ('PASS', 'FAIL', 'NOT_RUN'):
            raise ValueError('alternative validation command/result required')
        path = Path(check.get('log_path', ''))
        if not path.is_absolute() or not path.is_file() or path.is_symlink():
            raise ValueError('alternative validation log required')
        if hashlib.sha256(path.read_bytes()).hexdigest() != check.get('sha256'):
            raise ValueError('alternative validation log hash mismatch')
    return data


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest', required=True)
    p.add_argument('--root', required=True)
    p.add_argument('--issue', required=True)
    p.add_argument('--head', required=True)
    a = p.parse_args()
    try:
        data = validate(a.manifest, a.issue, a.head, a.root)
    except (ValueError, KeyError, TypeError, OSError) as e:
        print('PR evidence FAIL: ' + str(e), file=sys.stderr)
        return 1
    print('PR evidence UNAVAILABLE: ' + data['unavailable_reason'])
    print('Alternative validation records verified. State "화면 없음" in the PR body.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
