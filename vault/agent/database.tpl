{{ with secret "kv/data/waurd/backend" }}
DB_ROOT_PASSWORD_B64={{ .Data.data.DB_ROOT_PASSWORD | base64Encode }}
DB_USER_PASSWORD_B64={{ .Data.data.DB_USER_PASSWORD | base64Encode }}
GOOGLE_CLIENT_SECRET_B64={{ .Data.data.GOOGLE_CLIENT_SECRET | base64Encode }}
{{ end }}
