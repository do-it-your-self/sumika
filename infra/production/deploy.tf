# GitHub Actions が、アクセスキーを持たずに AWS を使うためのロール。
# このリポジトリの main で動くものだけが使える
resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

data "aws_iam_policy_document" "deploy_trust" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }

    # @ の後ろは GitHub の中の ID。同じ名前で作り直した別のリポジトリからは使えない。
    # gh api repos/do-it-your-self/sumika/actions/oidc/customization/sub で分かる
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"
      values   = ["repo:do-it-your-self@372691761/sumika@1508489812:ref:refs/heads/main"]
    }
  }
}

resource "aws_iam_role" "deploy" {
  name               = "sumika-deploy"
  assume_role_policy = data.aws_iam_policy_document.deploy_trust.json
}

data "aws_iam_policy_document" "deploy" {
  statement {
    sid       = "ReadSettings"
    actions   = ["ssm:GetParametersByPath", "ssm:GetParameter"]
    resources = ["arn:aws:ssm:${var.aws_region}:${var.aws_account_id}:parameter/sumika/production/*"]
  }

  statement {
    sid       = "DeployApi"
    actions   = ["lightsail:RegisterContainerImage", "lightsail:CreateContainerServiceDeployment"]
    resources = [aws_lightsail_container_service.api.arn]
  }

  # 対象を絞れない操作
  statement {
    sid = "PushImageAndWatchDeployment"
    actions = [
      "lightsail:CreateContainerServiceRegistryLogin",
      "lightsail:GetContainerServices",
      "lightsail:GetContainerServiceDeployments",
    ]
    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "deploy" {
  name   = "sumika-deploy"
  role   = aws_iam_role.deploy.id
  policy = data.aws_iam_policy_document.deploy.json
}
