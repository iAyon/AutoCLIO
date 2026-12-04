import time
import subprocess
import json

SERVICE_ARN = "arn:aws:apprunner:us-east-1:682033467946:service/columbia-library-datagraph/3e1150fa28484ae3af7f02f3b51d35d1"

def get_status():
    cmd = ["aws", "apprunner", "describe-service", "--service-arn", SERVICE_ARN, "--region", "us-east-1"]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0:
        data = json.loads(res.stdout)
        return data.get("Service", {}).get("Status"), data.get("Service", {}).get("ServiceUrl")
    return "ERROR", None

for i in range(60):
    status, url = get_status()
    print(f"Check {i+1}: Status={status}, URL=https://{url}")
    if status in ["RUNNING", "CREATE_FAILED", "FAILED"]:
        break
    time.sleep(10)
