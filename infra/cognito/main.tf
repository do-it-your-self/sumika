# 会社と一般ユーザーで 1 つのユーザープールを使い、会社はグループで見分ける
resource "aws_cognito_user_pool" "main" {
  name = "sumika"

  # 消すと cognito_sub が全部変わり、DB の users から指せなくなる
  deletion_protection = "ACTIVE"

  username_attributes      = ["email"]
  auto_verified_attributes = ["email"]

  # 開発中は、大文字と数字を必須にしない。公開する前に必須にする。
  # 条件を変えたら、アカウントを作る画面の文も合わせる
  password_policy {
    minimum_length                   = 8
    require_lowercase                = true
    require_uppercase                = false
    require_numbers                  = false
    require_symbols                  = false
    temporary_password_validity_days = 7
  }

  account_recovery_setting {
    recovery_mechanism {
      name     = "verified_email"
      priority = 1
    }
  }

  # 内見の品質。値は画面（frontend/src/viewing-quality/）が決める。
  # 一度足した属性は、消すことも、名前や条件を変えることもできない
  schema {
    name                = "viewing_quality"
    attribute_data_type = "String"
    mutable             = true

    string_attribute_constraints {
      min_length = 1
      max_length = 32
    }
  }
}

# 不動産会社。画面から登録した人は入らず、管理者だけが追加できる。
# 入っている人のアクセストークンには、cognito:groups にこの名前が載る
resource "aws_cognito_user_group" "company" {
  name         = "company"
  description  = "不動産会社"
  user_pool_id = aws_cognito_user_pool.main.id
}

# ブラウザーの画面から使うので、シークレットは持たせない
resource "aws_cognito_user_pool_client" "web" {
  name         = "sumika-web"
  user_pool_id = aws_cognito_user_pool.main.id

  generate_secret = false

  # 自前のログイン画面から、パスワードそのものを送らない SRP でログインする
  explicit_auth_flows = [
    "ALLOW_USER_SRP_AUTH",
    "ALLOW_REFRESH_TOKEN_AUTH",
  ]

  # 開発中に何度もログインし直さずに済むように、どれも Cognito の上限にする。
  # 盗まれたトークンも長く使えてしまうので、公開する前に短くする
  access_token_validity  = 24
  id_token_validity      = 24
  refresh_token_validity = 3650

  token_validity_units {
    access_token  = "hours"
    id_token      = "hours"
    refresh_token = "days"
  }

  # 足した属性は、ここに書かないと画面から読み書きできない。
  # 書くと、ここに無い属性は使えなくなるので、画面が使うものをすべて並べる
  read_attributes  = ["custom:viewing_quality", "email", "email_verified"]
  write_attributes = ["custom:viewing_quality", "email"]

  # 登録済みのメールアドレスかどうかを、ログインのエラーからは分からないようにする。
  # アカウントを作るときは、登録済みだと分かる
  prevent_user_existence_errors = "ENABLED"
}
