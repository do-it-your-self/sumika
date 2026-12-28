output "files_bucket" {
  description = "本番のファイルを置くバケット"
  value       = aws_s3_bucket.files.bucket
}
