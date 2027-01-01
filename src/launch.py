"""Packaged entry point. Record only explicit Windows logon launches."""
import sys
import startup


def run():
    automatic = '--autostart' in sys.argv
    stage = '加载组件'
    def report(result):
        if automatic:
            startup.record(result)
    report('启动未完成，原因未知')
    try:
        from J20Hub import main
        stage = '初始化控制台'
        main(report)
    except Exception as exc:
        code = getattr(exc, 'winerror', None)
        detail = f'Windows 错误 {code}' if code else type(exc).__name__
        report(stage + '失败 · ' + detail)
        raise


if __name__ == '__main__':
    run()
