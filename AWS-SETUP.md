# Deploy Andaaz Se from the AWS console

Use an AWS sandbox account you control and an IAM Identity Center or federated role. Keep passwords, session tokens, access keys, private videos and login codes out of GitHub and chat. There is no need to install Docker or AWS CLI on your PC for this path.

## 1. Prepare the account

1. Sign in to [AWS Management Console](https://console.aws.amazon.com/). Select **US East (N. Virginia) / us-east-1**. The deployment script explicitly targets that region. The recipe worker uses the [US Amazon Nova 2 Lite inference profile](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-2-lite.html). Model inputs may be processed across US regions. Review that with the cook before uploading.
2. Search **Billing and Cost Management**, open **Budgets**, choose **Create budget** and use a monthly cost template. Enter a limit you can afford and your email. Check the alert settings before saving. [Budget instructions](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-create.html). Alerts do not stop spend. One Fargate task and its public IPv4 address incur recurring charges even when idle. Build minutes, images, storage, logs, requests, inference, transcription and network usage can add charges.
3. Search **Amazon Bedrock**, open **Model catalog**, find **Amazon Nova 2 Lite**, then open the playground. Select the US inference profile, send a short text and a food photo you have permission to use. Check that you get a response. In a managed account, ask the account administrator to allow the US inference profile and its destination regions. The stack grants the worker its own runtime permissions.
4. Search **VPC** and check **Your VPCs** for a default VPC with default public subnets and an internet gateway. If using your own VPC, select public subnets with a route to that gateway and DNS enabled. Copy the VPC ID and comma-separated subnet IDs for step 2. The worker security group has no inbound rules.
5. Your deployment role needs CloudShell, CloudFormation, EC2 network descriptions and security groups, IAM role creation and PassRole, S3, ECR, CodeBuild, Lambda, CloudWatch Logs, Cognito, API Gateway, CloudFront, ECS/Fargate, SQS and DynamoDB management rights for the two stacks. Your account may also need permission to create service-linked roles. If these are restricted, have your administrator review infra/build.yml and infra/stack.yml. Never give the browser or worker the deployer role.

## 2. Upload the source and deploy

1. Click the terminal icon in the AWS console navigation bar to open [CloudShell](https://docs.aws.amazon.com/cloudshell/latest/userguide/getting-started.html) in N. Virginia. Use a standard internet-connected CloudShell environment. Select **Actions → Upload file** and upload **AndaazSe.zip** provided alongside this project. The archive excludes Git history, local databases, credentials, virtual environments and installed dependencies.
2. Run the following commands. Check the account number before the last command. Use an empty directory for the first extraction.

```bash
aws sts get-caller-identity
unzip AndaazSe.zip
cd AndaazSe
bash infra/deploy.sh
```

If using a custom VPC, replace the last command with the following, substituting real IDs.

```bash
VPC_ID=vpc-EXAMPLE PUBLIC_SUBNETS=subnet-ONE,subnet-TWO bash infra/deploy.sh
```

After an authorized GitHub push, you can instead clone the repository in CloudShell, enter its directory and run the same script. For a private repository use the ZIP route to avoid storing a GitHub token.

3. Under **CloudFormation → Stacks**, watch **andaaz-se-build** and **andaaz-se**. CodeBuild builds React and the Linux image, then pushes the image to ECR. CloudFormation provisions the API, worker, private storage, user pool and distribution. The script publishes the web files and public client configuration, then prints the HTTPS URL and user pool ID. Do not close CloudShell until the script finishes. If interrupted, check stack status first. Rerunning creates a new image and updates the existing stacks.
4. Under **andaaz-se → Outputs**, copy **URL** and **Pool**. The URL is the CloudFront website. **Bucket** holds private recordings and **Web** holds website files. Do not make either public.

## 3. Invite yourself

1. Search **Cognito → User pools** and select the pool matching **Pool**. Open **Users → Create user**.
2. Enter your email as the sign-in address, select the email invitation option and generate a temporary password. Create the user. See [AWS user invitations](https://docs.aws.amazon.com/cognito/latest/developerguide/how-to-create-user-accounts.html).
3. Open the CloudFront URL and choose **New recipe**. Sign in with the invited email and temporary password. Set a new password when prompted. Use the same process for other consenting cooks. The public home page and sample require no account.

## Release checks

- In a private browser window confirm the cookbook requires login. Use a second test account to verify it cannot open a copied job link.
- Upload a consented 30–60 second H.264 MP4 with clear Hindi or Hinglish speech. Try an ambiguous amount such as “thoda sa ghee.” Confirm size and duration, select the language, check consent, and generate.
- Refresh while processing. In **Drafts**, reopen the job. Verify an actual Amazon Transcribe job appears for clips containing audio. Check ECS service running count and CloudWatch logs if processing stalls.
- Compare every step against the clip, click speech and frame times, check the original words, and confirm that unsupported amounts remain estimated or unknown. Test one manual correction through **Save recipe → Start cooking → JSON → Print / PDF**. Open a second tab with an older version and check that its save is rejected.
- Delete the test job in the cookbook and check its jobs/ prefix in the media bucket. An uncompleted signed upload under temporary/ expires through a one-day lifecycle rule. Normalized video, cached evidence and recipes otherwise remain until deletion. AWS-managed transcription jobs have their own retention and deletion semantics. Check for leftovers if you cancel during a running transcription.
- Before a wider release, label 5–10 consented clips and record ingredient precision and recall, missing steps, unsupported exact quantities, timestamp errors, elapsed time and billing data. Review code-switching, noisy audio, silent actions and ambiguous spoon sizes. No accuracy or cost benchmark has been established.

## Troubleshooting and stopping charges

- **Build failure** — open CodeBuild → Build history → latest build → logs. Check Docker Hub pull limits, package access and account build quotas.
- **Stack failure** — open CloudFormation → Events and find the first failed resource. Correct the underlying permission, quota or network issue before retrying. Inspect any retained data before removing a failed stack.
- **Authentication or upload failure** — use the generated CloudFront URL. Confirm config.json contains the correct public app client, API URL and region. Check that the media bucket CORS origin exactly matches the site. Do not paste signed URLs into logs or issue reports.
- **Queue stalls** — open ECS → Clusters → the stack cluster → Services. Check the desired and running counts, task events and outbound connectivity. The job screen can requeue a queued job. Failed jobs can be retried up to the attempt cap when eligible.
- **Pause the worker** — in ECS update the service desired task count to zero and wait for running tasks to stop. Restore it to one before processing again. Redeployment defaults to one unless you set WORKERS=0. Queued messages eventually expire. Other resources can still accrue charges.
- **Remove the deployment** — export wanted recipes and original media first. Deletion is permanent. Delete jobs through the app, stop workers, empty the Web and Bucket buckets, then delete the andaaz-se stack. After it is gone, empty the build assets bucket and remove old ECR images, then delete andaaz-se-build. Review CloudWatch log groups, Transcribe jobs and Billing for remaining usage. Do not remove images used by an active Lambda or ECS task.
