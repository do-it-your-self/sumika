#!/usr/bin/env bash
# API のイメージを作り、Lightsail のコンテナーサービスで動かす。GitHub Actions が動かす。
# 環境変数の値はシークレットを含むので、ログに出さない
set -euo pipefail

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

echo "イメージを作って、Lightsail に置きます"
aws lightsail create-container-service-registry-login --query registryLogin --output json > "$work/login.json"
registry=$(jq -r .registry "$work/login.json")
jq -r .password "$work/login.json" |
  docker login --username "$(jq -r .username "$work/login.json")" --password-stdin "$registry"
docker build --platform linux/amd64 --tag "$registry/sr:api" backend
docker push "$registry/sr:api" | tee "$work/push.txt"
digest=$(grep -oE 'sha256:[0-9a-f]{64}' "$work/push.txt" | tail -n 1)
image=$(aws lightsail register-container-image --service-name "$SERVICE" --label api \
  --digest "$digest" --query containerImage.image --output text)

echo "$image をデプロイします"
aws ssm get-parameters-by-path --path /sumika/production/api --with-decryption --output json > "$work/parameters.json"
jq --arg service "$SERVICE" --arg image "$image" '{
  serviceName: $service,
  containers: {
    api: {
      image: $image,
      ports: {"8000": "HTTP"},
      environment: (.Parameters | map({key: (.Name | split("/") | last), value: .Value}) | from_entries)
    }
  },
  publicEndpoint: {
    containerName: "api",
    containerPort: 8000,
    healthCheck: {path: "/api/health", intervalSeconds: 10, timeoutSeconds: 5, unhealthyThreshold: 10}
  }
}' "$work/parameters.json" > "$work/deployment.json"
version=$(aws lightsail create-container-service-deployment --cli-input-json "file://$work/deployment.json" \
  --query containerService.nextDeployment.version --output text)

for _ in $(seq 90); do
  state=$(aws lightsail get-container-service-deployments --service-name "$SERVICE" \
    --query "deployments[?version==\`$version\`].state | [0]" --output text)
  echo "バージョン $version: $state"
  if [ "$state" = ACTIVE ]; then exit 0; fi
  if [ "$state" = FAILED ]; then
    echo "API を起動できませんでした。前のバージョンが動いたままです。Lightsail の画面でログを確かめてください" >&2
    exit 1
  fi
  sleep 10
done
echo "15 分待っても、API の起動が終わりませんでした" >&2
exit 1
