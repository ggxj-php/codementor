#!/usr/bin/env python3
"""把判题函数代码更新到 FunctionGraph，并做一次同步调用验证。

环境变量：
    HUAWEI_AK / HUAWEI_SK / HUAWEI_PROJECT_ID / HUAWEI_REGION
    EDU_JUDGE_FUNCTION_URN
"""
import base64
import io
import json
import os
import sys
import zipfile
from pathlib import Path

from huaweicloudsdkcore.auth.credentials import BasicCredentials
from huaweicloudsdkfunctiongraph.v2 import FunctionGraphClient
from huaweicloudsdkfunctiongraph.v2.model import (
    FuncCode,
    InvokeFunctionRequest,
    UpdateFunctionCodeRequest,
    UpdateFunctionCodeRequestBody,
)
from huaweicloudsdkfunctiongraph.v2.region.functiongraph_region import FunctionGraphRegion

ROOT = Path(__file__).resolve().parents[1]
CODE_PATH = ROOT / "scripts" / "functiongraph_judge" / "index.py"


def main():
    ak = os.environ.get("HUAWEI_AK", "").strip()
    sk = os.environ.get("HUAWEI_SK", "").strip()
    project_id = os.environ.get("HUAWEI_PROJECT_ID", "").strip()
    region = os.environ.get("HUAWEI_REGION", "cn-southwest-2").strip()
    urn = os.environ.get("EDU_JUDGE_FUNCTION_URN", "").strip()
    if not all((ak, sk, project_id, urn)):
        raise SystemExit("缺少 HUAWEI_AK/HUAWEI_SK/HUAWEI_PROJECT_ID/EDU_JUDGE_FUNCTION_URN")

    client = FunctionGraphClient.new_builder() \
        .with_credentials(BasicCredentials(ak, sk, project_id)) \
        .with_region(FunctionGraphRegion.value_of(region)).build()

    code = CODE_PATH.read_text(encoding="utf-8")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as bundle:
        bundle.writestr("index.py", code)
    body = UpdateFunctionCodeRequestBody(
        code_type="zip",
        code_filename="index.zip",
        func_code=FuncCode(file=base64.b64encode(buffer.getvalue()).decode("ascii")),
    )
    client.update_function_code(UpdateFunctionCodeRequest(function_urn=urn, body=body))
    print("函数代码已更新")

    payload = {
        "code": "import sys\nprint(' '.join(sys.stdin.read().split()))\n",
        "tests": [
            {"input": "1 2 3", "expected": "1 2 3"},
            {"input": "", "expected": ""},
        ],
        "time_limit_ms": 2000,
    }
    resp = client.invoke_function(InvokeFunctionRequest(function_urn=urn, body=payload))
    print("status:", resp.status)
    try:
        result = json.loads(resp.result)
        print("result:", json.dumps(result, ensure_ascii=False)[:500])
    except (TypeError, ValueError):
        print("raw:", (resp.result or "")[:500])
    return 0


if __name__ == "__main__":
    sys.exit(main())
