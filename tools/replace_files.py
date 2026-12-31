"""版の切り替えと版上げで使う既存ファイルの差し替え。"""
import os
from pathlib import Path
import stat
import tempfile


def replace_files(root, files):
    """各ファイルの隣に新版と復元用の原本を用意し、全件を検証してから置換する。"""
    pending, originals, temporary = {}, {}, set()

    def stage(path, content):
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.' + path.name + '.',
                                         delete=False) as stream:
            tmp = Path(stream.name)
            temporary.add(tmp)
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        if tmp.read_bytes() != content:
            raise OSError(f'{path} の書き込みを確認できません')
        tmp.chmod(stat.S_IMODE(path.stat().st_mode))
        return tmp

    replaced = []
    try:
        for name, text in files.items():
            path = Path(root) / name
            originals[path] = stage(path, path.read_bytes())
            pending[path] = stage(path, text.encode('utf-8'))
        for path, tmp in pending.items():
            os.replace(tmp, path)
            replaced.append(path)
    except BaseException as error:
        # 復元中にも障害が起きた場合は、復元できなかった原本を残して場所を伝える。
        failed = []
        for path in reversed(replaced):
            backup = originals[path]
            try:
                os.replace(backup, path)
            except OSError:
                temporary.discard(backup)
                failed.append(str(backup))
        if failed:
            raise OSError('復元できませんでした。原本: ' + ', '.join(failed)) from error
        raise
    finally:
        for tmp in temporary:
            tmp.unlink(missing_ok=True)
