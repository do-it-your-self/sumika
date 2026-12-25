output "bucket" {
  description = "backend/.env の UPLOADS_BUCKET に入れる"
  value       = aws_s3_bucket.uploads.bucket
}

output "uploads_user" {
  description = "バックエンドが使う利用者。アクセスキーは aws iam create-access-key --user-name で作る"
  value       = aws_iam_user.uploads.name
}
