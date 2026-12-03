output "s3_bucket_name" {
  value       = aws_s3_bucket.files.bucket
  description = "S3 bucket name for app file attachments - set as S3_BUCKET in Coolify"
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
