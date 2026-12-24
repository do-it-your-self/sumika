output "bucket" {
  description = "backend/.env の UPLOADS_BUCKET に入れる"
  value       = aws_s3_bucket.uploads.bucket
}
