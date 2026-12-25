"""ファイルを S3 に置く。本物の S3 にはつながず、送るはずのリクエストを確かめる。"""

from io import BytesIO

import boto3
from botocore.stub import ANY, Stubber

from app.uploads.storage import S3Bucket


def test_s3_bucket_saves_reads_and_deletes_by_path():
    client = boto3.client(
        "s3", region_name="ap-northeast-1", aws_access_key_id="test", aws_secret_access_key="test"
    )
    bucket = S3Bucket(client, "sample-uploads")
    place = {"Bucket": "sample-uploads", "Key": "properties/1/abc"}
    with Stubber(client) as stubber:
        stubber.add_response(
            "put_object",
            {},
            {**place, "Body": ANY, "ContentType": "application/pdf", "ChecksumAlgorithm": ANY},
        )
        stubber.add_response("get_object", {"Body": BytesIO(b"%PDF-1.7")}, place)
        stubber.add_response("delete_object", {}, place)

        bucket.save("properties/1/abc", BytesIO(b"%PDF-1.7"), "application/pdf")
        assert bucket.read("properties/1/abc") == b"%PDF-1.7"
        bucket.delete("properties/1/abc")

        stubber.add_response("head_object", {}, place)
        assert bucket.exists("properties/1/abc")
        stubber.add_client_error("head_object", "404", http_status_code=404, expected_params=place)
        assert not bucket.exists("properties/1/abc")

        stubber.assert_no_pending_responses()
    assert (bucket.kind, bucket.location) == ("s3", "s3://sample-uploads")
