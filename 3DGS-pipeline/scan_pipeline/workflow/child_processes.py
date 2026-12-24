"""このコマンドが終わるときに、動かしていたソフトも終わらせる。

Windows では、親のプロセスだけが強制終了されると、子は残る。残ったソフトが書いている結果に、
流し直したソフトも書くと、結果が壊れてしまう。
"""

import sys


def end_programs_with_this_process() -> None:
    """このあとで動かすソフトは、このプロセスがどう終わっても、一緒に終わる。"""
    if sys.platform != "win32":
        return
    import win32api
    import win32job

    job = win32job.CreateJobObject(None, "")
    kind = win32job.JobObjectExtendedLimitInformation
    limits = win32job.QueryInformationJobObject(job, kind)
    limits["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    win32job.SetInformationJobObject(job, kind, limits)
    win32job.AssignProcessToJobObject(job, win32api.GetCurrentProcess())
    # ハンドルが閉じると、すべて終わる。Python には閉じさせず、終わるときに OS に閉じさせる
    job.Detach()
