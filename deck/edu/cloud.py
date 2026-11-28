"""华为云客户端封装：FunctionGraph 判题 + OBS 对象存储。

所有凭据只从环境变量读取（服务器 /etc/codementor/env），不写进仓库。
"""
import json
import os
from functools import lru_cache

from .judge import JudgeResult


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


@lru_cache(maxsize=1)
def _functiongraph_client():
    from huaweicloudsdkcore.auth.credentials import BasicCredentials
    from huaweicloudsdkfunctiongraph.v2 import FunctionGraphClient
    from huaweicloudsdkfunctiongraph.v2.region.functiongraph_region import FunctionGraphRegion

    ak = _env("HUAWEI_AK")
    sk = _env("HUAWEI_SK")
    project_id = _env("HUAWEI_PROJECT_ID")
    region = _env("HUAWEI_REGION", "cn-southwest-2")
    if not all((ak, sk, project_id)):
        raise RuntimeError("缺少 HUAWEI_AK / HUAWEI_SK / HUAWEI_PROJECT_ID")
    return FunctionGraphClient.new_builder() \
        .with_credentials(BasicCredentials(ak, sk, project_id)) \
        .with_region(FunctionGraphRegion.value_of(region)).build()


def invoke_judge_function(exercise_id: int, code: str, tests: list[dict]) -> JudgeResult:
    """同步调用 FunctionGraph 判题函数。"""
    from huaweicloudsdkfunctiongraph.v2.model import InvokeFunctionRequest

    urn = _env("EDU_JUDGE_FUNCTION_URN")
    if not urn:
        raise RuntimeError("没有配置 EDU_JUDGE_FUNCTION_URN")
    payload = {
        "exercise_id": exercise_id,
        "code": code,
        "tests": tests,
        "time_limit_ms": int(_env("EDU_JUDGE_TIME_LIMIT_MS", "2000")),
        "memory_mb": int(_env("EDU_JUDGE_MEMORY_MB", "256")),
    }
    response = _functiongraph_client().invoke_function(
        InvokeFunctionRequest(function_urn=urn, body=payload, x_cff_request_version="v1")
    )
    raw = response.result or "{}"
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise RuntimeError(f"函数返回不是 JSON：{raw[:200]}") from exc
    return JudgeResult(
        verdict=data.get("verdict") or "error",
        passed=int(data.get("passed") or 0),
        total=int(data.get("total") or len(tests)),
        failed_cases=data.get("failed_cases") or [],
        stdout=str(data.get("stdout") or "")[:20000],
        stderr=str(data.get("stderr") or "")[:20000],
        elapsed_ms=int(data.get("elapsed_ms") or 0),
        error=str(data.get("error") or ""),
        backend="functiongraph",
    )


@lru_cache(maxsize=1)
def _obs_client():
    from obs import ObsClient

    ak = _env("HUAWEI_AK")
    sk = _env("HUAWEI_SK")
    endpoint = _env("EDU_OBS_ENDPOINT", "https://obs.cn-southwest-2.myhuaweicloud.com")
    if not all((ak, sk)):
        raise RuntimeError("缺少 HUAWEI_AK / HUAWEI_SK")
    return ObsClient(access_key_id=ak, secret_access_key=sk, server=endpoint)


def obs_put_bytes(key: str, data: bytes, content_type: str = "application/octet-stream") -> bool:
    bucket = _env("EDU_OBS_BUCKET")
    if not bucket:
        raise RuntimeError("没有配置 EDU_OBS_BUCKET")
    resp = _obs_client().putContent(bucket, key, data, headers={"ContentType": content_type})
    return bool(resp.status < 300)


def obs_put_text(key: str, text: str, content_type: str = "text/plain; charset=utf-8") -> bool:
    return obs_put_bytes(key, text.encode("utf-8"), content_type)


def obs_health() -> dict:
    try:
        bucket = _env("EDU_OBS_BUCKET")
        if not bucket:
            return {"configured": False, "ok": False, "error": "EDU_OBS_BUCKET 未配置"}
        resp = _obs_client().headBucket(bucket)
        return {"configured": True, "ok": 200 <= int(resp.status) < 300, "bucket": bucket}
    except Exception as exc:                          # noqa: BLE001
        return {"configured": True, "ok": False, "error": str(exc)[:200]}


def lts_health() -> dict:
    try:
        from huaweicloudsdklts.v2 import LtsClient
        from huaweicloudsdklts.v2.model import ListLogGroupsRequest
        from huaweicloudsdklts.v2.region.lts_region import LtsRegion

        ak = _env("HUAWEI_AK")
        sk = _env("HUAWEI_SK")
        project_id = _env("HUAWEI_PROJECT_ID")
        region = _env("HUAWEI_REGION", "cn-southwest-2")
        if not all((ak, sk, project_id)):
            return {"configured": False, "ok": False, "error": "缺少 HUAWEI_AK / HUAWEI_SK / HUAWEI_PROJECT_ID"}
        from huaweicloudsdkcore.auth.credentials import BasicCredentials

        client = LtsClient.new_builder() \
            .with_credentials(BasicCredentials(ak, sk, project_id)) \
            .with_region(LtsRegion.value_of(region)).build()
        resp = client.list_log_groups(ListLogGroupsRequest())
        names = [g.log_group_name for g in (resp.log_groups or [])]
        return {"configured": True, "ok": "codementor-demo" in names, "groups": names[:10]}
    except Exception as exc:                          # noqa: BLE001
        return {"configured": True, "ok": False, "error": str(exc)[:200]}


def functiongraph_health() -> dict:
    try:
        from huaweicloudsdkfunctiongraph.v2.model import ListFunctionsRequest

        resp = _functiongraph_client().list_functions(ListFunctionsRequest())
        names = [f.func_name for f in (resp.functions or [])]
        urn = _env("EDU_JUDGE_FUNCTION_URN")
        return {"configured": bool(urn), "ok": any(n == "codementor-judge" for n in names),
                "functions": names[:10]}
    except Exception as exc:                          # noqa: BLE001
        return {"configured": True, "ok": False, "error": str(exc)[:200]}
