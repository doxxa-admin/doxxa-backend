output "s3_bucket_name" {
  value       = aws_s3_bucket.files.bucket
  description = "S3 bucket name for app file attachments - set as S3_BUCKET in Coolify"
}

output "s3_access_key_id_ssm" {
  value       = aws_ssm_parameter.s3_access_key_id.name
  description = "SSM param holding AWS_ACCESS_KEY_ID for the app IAM user"
}

output "s3_secret_access_key_ssm" {
  value       = aws_ssm_parameter.s3_secret_access_key.name
  description = "SSM param holding AWS_SECRET_ACCESS_KEY for the app IAM user"
}

output "carenote_ec2_public_ip" {
  value       = data.aws_instance.carenote.public_ip
  description = "Public IP of the existing CareNote EC2 to use for Doxxa DNS"
}

output "dns_reminder" {
  value = "REMINDER: This stack reuses the existing CareNote EC2. The public IP can change if the instance is stopped/started; update DNS A records accordingly."
}

output "dns_setup" {
  value = <<EOT
Point your DNS to the existing EC2 public IP.
For doxxa.com, create these A records:
Type    Name     Value
A       api      ${data.aws_instance.carenote.public_ip}
A       app      ${data.aws_instance.carenote.public_ip}
EOT
}
