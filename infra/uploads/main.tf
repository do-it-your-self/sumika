# 物件の資料に添えた PDF や画像を置く。読み書きするのは API だけで、外には公開しない
resource "aws_s3_bucket" "uploads" {
  # バケットの名前は、ほかの人のものとも重ねられないので、後ろの文字は AWS に決めてもらう
  bucket_prefix = "sumika-uploads-"
}

resource "aws_s3_bucket_public_access_block" "uploads" {
  bucket = aws_s3_bucket.uploads.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# 開発中は、いくつものブランチが同じバケットを使う。
# あるブランチで消したファイルを、ほかのブランチがまだ使っていても、戻せるようにする
resource "aws_s3_bucket_versioning" "uploads" {
  bucket = aws_s3_bucket.uploads.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "uploads" {
  # バージョニングを有効にしてから作る
  bucket = aws_s3_bucket_versioning.uploads.bucket

  rule {
    id     = "delete-removed-files"
    status = "Enabled"
    filter {}

    noncurrent_version_expiration {
      noncurrent_days = 30
    }

    expiration {
      expired_object_delete_marker = true
    }

    # 大きいファイルは分けて送るので、途中で失敗すると、送った分だけが残る
    abort_incomplete_multipart_upload {
      days_after_initiation = 1
    }
  }
}
