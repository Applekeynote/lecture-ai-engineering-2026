variable "gemini_secret_name" {
  description = "作成済みの Gemini API キーのシークレット名。未設定なら Bedrock を使う"
  type        = string
  default     = null
}

data "aws_secretsmanager_secret" "gemini" {
  count = var.gemini_secret_name == null ? 0 : 1
  name  = var.gemini_secret_name
}

resource "aws_iam_role_policy" "chat_lambda_gemini" {
  count = var.gemini_secret_name == null ? 0 : 1
  name  = "gemini-read-key"
  role  = aws_iam_role.chat_lambda.name
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "secretsmanager:GetSecretValue"
      Resource = data.aws_secretsmanager_secret.gemini[0].arn
    }]
  })
}
