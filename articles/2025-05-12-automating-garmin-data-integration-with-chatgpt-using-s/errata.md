# Errata

## 2026-12-28 — Credentials, access rights and where your health data goes

Type: correction
Status: published
Editor: First AI Movers

This article says that credentials are rotated automatically through AWS Secrets Manager. That does not happen by itself. You have to set up the rotation, and for an outside service such as Garmin it normally needs a function that changes the password there. The template in this article has none.

This article gives the function the policy SecretsManagerReadWrite. It allows every action of Secrets Manager on all resources. The function only has to read its own secrets. Give it a policy that allows only that.

This article says that users keep full control over their data flow. That is wrong. The setup sends health data to OpenAI. By default, OpenAI keeps logs to detect abuse for up to 30 days, in some cases longer, and they can contain your text. The cloud version also uses AWS and text messages. The result does not replace a doctor.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [AWS, rotation of secrets](https://docs.aws.amazon.com/secretsmanager/latest/userguide/rotating-secrets.html), [AWS, SecretsManagerReadWrite](https://docs.aws.amazon.com/aws-managed-policy/latest/reference/SecretsManagerReadWrite.html), [OpenAI, data controls of the API](https://developers.openai.com/api/docs/guides/your-data)

Affected section: The statements named above
