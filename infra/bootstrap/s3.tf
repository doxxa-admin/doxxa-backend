data "aws_caller_identity" "current" {}

resource "aws_s3_bucket" "files" {
  bucket = "doxxa-files-${data.aws_caller_identity.current.account_id}"

  tags = {
    Name = "doxxa-files"
  }
}

resource "aws_s3_bucket_versioning" "files" {
  bucket = aws_s3_bucket.files.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "files" {
  bucket = aws_s3_bucket.files.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "files" {
  bucket = aws_s3_bucket.files.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "files" {
  bucket = aws_s3_bucket.files.id

  rule {
    id     = "expire-old-versions"
    status = "Enabled"

    noncurrent_version_expiration {
      noncurrent_days = 90
    }
  }
}

resource "aws_iam_user" "doxxa_app" {
  name = "doxxa-app"

  tags = {
    Name = "doxxa-app"
  }
}

resource "aws_iam_user_policy" "doxxa_app_s3" {
  name = "doxxa-app-s3"
  user = aws_iam_user.doxxa_app.name

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "s3:PutObject",
          "s3:GetObject",
          "s3:DeleteObject"
        ]
        Resource = "${aws_s3_bucket.files.arn}/*"
      },
      {
        Effect   = "Allow"
        Action   = ["s3:ListBucket"]
        Resource = aws_s3_bucket.files.arn
      }
    ]
  })
}

resource "aws_iam_access_key" "doxxa_app" {
  user = aws_iam_user.doxxa_app.name
}

resource "aws_ssm_parameter" "s3_access_key_id" {
  name  = "/doxxa/app/aws-access-key-id"
  type  = "SecureString"
  value = aws_iam_access_key.doxxa_app.id
}

resource "aws_ssm_parameter" "s3_secret_access_key" {
  name  = "/doxxa/app/aws-secret-access-key"
  type  = "SecureString"
  value = aws_iam_access_key.doxxa_app.secret
}
