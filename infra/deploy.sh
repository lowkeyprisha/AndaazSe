#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export AWS_REGION=us-east-1 AWS_DEFAULT_REGION=us-east-1 AWS_PAGER=''
stack=andaaz-se
out() {
  aws cloudformation describe-stacks --stack-name "$1" --query "Stacks[0].Outputs[?OutputKey=='$2'].OutputValue | [0]" --output text
}
vpc=${VPC_ID:-$(aws ec2 describe-vpcs --filters Name=is-default,Values=true --query 'Vpcs[0].VpcId' --output text)}
if [[ "$vpc" == None ]]; then echo "Set VPC_ID and PUBLIC_SUBNETS for a VPC with internet access."; exit 1; fi
subnets=${PUBLIC_SUBNETS:-$(aws ec2 describe-subnets --filters Name=vpc-id,Values="$vpc" Name=default-for-az,Values=true --query 'Subnets[:3].SubnetId' --output text | tr '\t' ',')}
[[ -n "$subnets" ]] || { echo "Set PUBLIC_SUBNETS"; exit 1; }
aws sts get-caller-identity
aws cloudformation deploy --stack-name "$stack-build" --template-file infra/build.yml --capabilities CAPABILITY_IAM --no-fail-on-empty-changeset
assets=$(out "$stack-build" Assets)
repo=$(out "$stack-build" Repo)
tag="build-$(date +%s)"
tmp=$(mktemp -d)
zip -q -r "$tmp/source.zip" backend/*.py backend/requirements.txt backend/linux.lock backend/Dockerfile frontend/src frontend/public/halwa.webp frontend/package*.json frontend/index.html frontend/tsconfig.json frontend/vite.config.js
aws s3 cp "$tmp/source.zip" "s3://$assets/source.zip"
build=$(aws codebuild start-build --project-name "$(out "$stack-build" Builder)" --environment-variables-override name=TAG,value="$tag",type=PLAINTEXT --query build.id --output text)
echo "CodeBuild $build"
while true; do
  status=$(aws codebuild batch-get-builds --ids "$build" --query 'builds[0].buildStatus' --output text)
  case "$status" in
    SUCCEEDED) break ;;
    IN_PROGRESS) sleep 12 ;;
    *) echo "Build $status. Open CodeBuild > Build history for logs."; exit 1 ;;
  esac
done
aws cloudformation deploy --template-file infra/stack.yml --stack-name "$stack" --capabilities CAPABILITY_IAM --parameter-overrides Image="$repo:$tag" Vpc="$vpc" Subnets="$subnets" Workers="${WORKERS:-1}" --no-fail-on-empty-changeset
web=$(out "$stack" Web)
printf '{"api":"%s","client":"%s","region":"us-east-1"}' "$(out "$stack" API)" "$(out "$stack" Client)" > "$tmp/config.json"
aws s3 cp "$tmp/config.json" "s3://$web/config.json" --content-type application/json --cache-control no-store
aws s3 sync "s3://$assets/web/$tag/" "s3://$web/"
aws cloudfront create-invalidation --distribution-id "$(out "$stack" Distribution)" --paths '/*' >/dev/null
echo "Open $(out "$stack" URL)"
echo "Invite your first cook in Cognito user pool $(out "$stack" Pool)"
