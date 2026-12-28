# 本番のファイルを置く。中の分け方は、開発用のバケット（infra/uploads）と同じ。
# documents/ の下は物件の ID で分けるので、開発と同じバケットにすると、別の物件のファイルが混ざる。
# 開発用のキーで読めないように、名前は sumika-uploads- で始めない
resource "aws_s3_bucket" "files" {
  bucket_prefix = "sumika-production-"

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_s3_bucket_public_access_block" "files" {
  bucket = aws_s3_bucket.files.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "files" {
  bucket = aws_s3_bucket.files.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "files" {
  # バージョニングを有効にしてから作る
  bucket = aws_s3_bucket_versioning.files.bucket

  # スキャンは作り直しに時間がかかるので、消したり上書きしたりしても戻せるように残す
  rule {
    id     = "delete-removed-documents"
    status = "Enabled"

    filter {
      prefix = "documents/"
    }

    noncurrent_version_expiration {
      noncurrent_days = 30
    }

    expiration {
      expired_object_delete_marker = true
    }
  }

  rule {
    id     = "delete-unfinished-uploads"
    status = "Enabled"
    filter {}

    abort_incomplete_multipart_upload {
      days_after_initiation = 1
    }
  }
}

# 公開した画面が、API から受け取った URL で、スキャンを直接読めるようにする
resource "aws_s3_bucket_cors_configuration" "files" {
  bucket = aws_s3_bucket.files.id

  cors_rule {
    allowed_methods = ["GET"]
    allowed_origins = [var.site_url]
    max_age_seconds = 3600
  }
}

# API が、ファイルを読み書きするときに使う利用者。Lightsail のコンテナーには、ロールを割り当てられない。
# アクセスキーは infra/scripts/set_production_secrets.py で作る（state にシークレットを増やさないため）
resource "aws_iam_user" "files" {
  name = "sumika-production-files"
}

data "aws_iam_policy_document" "files" {
  statement {
    sid       = "ReadAndWriteFiles"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
    resources = ["${aws_s3_bucket.files.arn}/*"]
  }

  statement {
    sid       = "FindFiles"
    actions   = ["s3:ListBucket"]
    resources = [aws_s3_bucket.files.arn]
  }
}

resource "aws_iam_user_policy" "files" {
  name   = "sumika-production-files"
  user   = aws_iam_user.files.name
  policy = data.aws_iam_policy_document.files.json
}
