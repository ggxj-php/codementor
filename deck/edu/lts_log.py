"""应用日志 → 华为云 LTS。

之前只有 LTS 健康检查，日志实际落在 /var/log/codementor/app.log。
这里接华为云 LTS Python Producer SDK：应用日志 / HTTP 访问日志以 JSON 行
异步上报到 LTS，同时继续写本地文件作为兜底。

环境变量：
  HUAWEI_AK / HUAWEI_SK / HUAWEI_PROJECT_ID / HUAWEI_REGION
  LTS_LOG_GROUP_ID / LTS_LOG_STREAM_ID       # 建议显式配置
  LTS_LOG_GROUP_NAME / LTS_LOG_STREAM_NAME   # 未配 ID 时自动查找
  LTS_ENDPOINT                                # 默认 lts-access.<region>.myhuaweicloud.com:8102
"""
import json
import logging
import os
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SDK_ROOT = ROOT / "third_party" / "huaweicloud-lts-sdk-python"
if str(SDK_ROOT) not in sys.path:
    sys.path.insert(0, str(SDK_ROOT))

_lock = threading.Lock()
_producer = None
_producer_broken = False
_ids = None
_installed = False


def _env(name, default=""):
    return os.environ.get(name, default).strip()


def _endpoint():
    explicit = _env("LTS_ENDPOINT")
    if explicit:
        return explicit
    region = _env("HUAWEI_REGION", "cn-southwest-2")
    return f"https://lts-access.{region}.myhuaweicloud.com:8102"


def _discover_ids():
    """没有显式 ID 时按日志组名/流名查一次；失败返回 (None, None)。"""
    group = _env("LTS_LOG_GROUP_NAME", "codementor-demo")
    stream = _env("LTS_LOG_STREAM_NAME", "app")
    try:
        from huaweicloudsdkcore.auth.credentials import BasicCredentials
        from huaweicloudsdklts.v2 import LtsClient
        from huaweicloudsdklts.v2.model import ListLogGroupsRequest, ListLogStreamsRequest
        from huaweicloudsdklts.v2.region.lts_region import LtsRegion
        client = LtsClient.new_builder().with_credentials(BasicCredentials(
            _env("HUAWEI_AK"), _env("HUAWEI_SK"), _env("HUAWEI_PROJECT_ID")
        )).with_region(LtsRegion.value_of(_env("HUAWEI_REGION", "cn-southwest-2"))).build()
        group_id = None
        for g in (client.list_log_groups(ListLogGroupsRequest()).log_groups or []):
            if g.log_group_name == group:
                group_id = g.log_group_id
                break
        if not group_id:
            return None, None
        stream_id = None
        for s in (client.list_log_streams(ListLogStreamsRequest(log_group_name=group)).log_streams or []):
            if s.log_stream_name == stream:
                stream_id = s.log_stream_id
                break
        return group_id, stream_id
    except Exception:
        return None, None


def _init():
    global _producer, _ids, _producer_broken
    if _producer is not None or _producer_broken:
        return _producer
    with _lock:
        if _producer is not None or _producer_broken:
            return _producer
        if _env("LTS_LOG_DISABLED", "").lower() in ("1", "true", "yes"):
            _producer_broken = True
            return None
        if not all((_env("HUAWEI_AK"), _env("HUAWEI_SK"), _env("HUAWEI_PROJECT_ID"))):
            _producer_broken = True
            return None
        group_id = _env("LTS_LOG_GROUP_ID")
        stream_id = _env("LTS_LOG_STREAM_ID")
        # 自动发现会调 LTS 管理 API，启动时可能卡网络；只在显式开启时做
        if (not group_id or not stream_id) and _env("LTS_AUTO_DISCOVER", "").lower() in ("1", "true", "yes"):
            group_id, stream_id = _discover_ids()
        if not group_id or not stream_id:
            _producer_broken = True
            return None
        try:
            from producer.core.producer import Producer
            from producer.model.config import Config
            cfg = Config()
            cfg.endpoint = _endpoint()
            cfg.access_key = _env("HUAWEI_AK")
            cfg.access_secret = _env("HUAWEI_SK")
            cfg.region_id = _env("HUAWEI_REGION", "cn-southwest-2")
            cfg.project_id = _env("HUAWEI_PROJECT_ID")
            cfg.batch_count_threshold = 50
            cfg.linger_ms = 1000
            cfg.retries = 3
            _producer = Producer.init_producer(cfg)
            _producer.start_producer()
            _ids = (group_id, stream_id)
        except Exception as exc:                     # noqa: BLE001
            _producer_broken = True
            print(f"[lts] producer 初始化失败，日志只保留本地：{exc}", file=sys.stderr, flush=True)
            return None
        return _producer


def _init_async():
    """后台初始化 producer，绝不让网络问题卡住请求线程。"""
    if _producer is not None or _producer_broken:
        return
    threading.Thread(target=_init, name="lts-init", daemon=True).start()


def enabled() -> bool:
    # 只反映「已初始化成功」，不在这里触发网络请求
    return _producer is not None and _ids is not None


def emit(event: str, **fields) -> None:
    """异步上报一条结构化日志；任何失败都不能影响业务。"""
    producer = _producer
    if producer is None:
        _init_async()
        return
    if not _ids:
        return
    try:
        from producer.model import lts_store
        entry = {"timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                 "service": "codementor", "event": event}
        entry.update(fields)
        line = json.dumps(entry, ensure_ascii=False, default=str)
        log = lts_store.generate_log([line], {"service": "codementor"})
        producer.send_log(_ids[0], _ids[1], log)
    except Exception:                                # noqa: BLE001
        pass


class _LTSHandler(logging.Handler):
    def emit(self, record):
        try:
            emit("app_log", level=record.levelname, logger=record.name,
                 message=self.format(record))
        except Exception:                            # noqa: BLE001
            pass


def install(level: int = logging.INFO) -> bool:
    """挂到 root / uvicorn 日志上；只挂一次。"""
    global _installed
    if _installed:
        return enabled()
    _installed = True
    handler = _LTSHandler()
    handler.setLevel(level)
    handler.setFormatter(logging.Formatter("%(message)s"))
    root = logging.getLogger()
    root.addHandler(handler)
    for name in ("uvicorn", "uvicorn.access", "codementor"):
        logging.getLogger(name).addHandler(handler)
    return enabled()


def health() -> dict:
    ok = enabled()
    return {
        "configured": bool(_env("HUAWEI_AK") and _env("HUAWEI_SK") and _env("HUAWEI_PROJECT_ID")),
        "ok": ok,
        "backend": "lts" if ok else "file",
        "endpoint": _endpoint(),
        "group_id": (_ids or ("", ""))[0],
        "stream_id": (_ids or ("", ""))[1],
    }
