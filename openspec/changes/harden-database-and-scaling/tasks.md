## 1. Database Secret Synchronization

- [x] 1.1 Create a new Lambda function in `librechat_cdk/lambda/secret_sync` to update the secret value
- [x] 1.2 Implement the sync logic in the Lambda to write the cluster endpoint to the `/librechat/db/url` secret
- [x] 1.3 Add the Lambda function and a Custom Resource provider to `DatabaseStack` in `librechat_cdk/stacks/database_stack.py`
- [x] 1.4 Configure the Custom Resource to trigger the Lambda whenever the Aurora cluster endpoint changes

## 2. ECS Memory Scaling

- [x] 2.1 Add memory scaling logic to `ApplicationStack` in `librechat_cdk/stacks/application_stack.py`
- [x] 2.2 Create a CloudWatch Alarm for the ECS service memory utilization (threshold 80%)
- [x] 2.3 Configure the `applicationautoscaling` scaling policy to trigger based on the memory alarm
- [x] 2.4 Verify that scaling policies for both CPU and Memory are active and configured correctly

## 3. Verification

- [x] 3.1 Run `cdk synth` to ensure no synthesis errors
- [ ] 3.2 Deploy the changes to a DEV environment
- [ ] 3.3 Verify the `/librechat/db/url` secret is updated correctly
- [ ] 3.4 Verify memory scaling policy is visible in the AWS Console/CLI
