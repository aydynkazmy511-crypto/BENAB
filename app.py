from flask import Flask

app = Flask(__name__)

@app.route("/")
def home():
    return """
    <html lang="fa" dir="rtl">
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <body style="background:#090812;color:white;text-align:center;font-family:tahoma;padding:40px">
    <h1 style="color:#bd8cff">BENAB</h1>
    <h3>به دنیای بناب خوش آمدید</h3>
    <p>یک شبکه اجتماعی جدید، با طراحی اختصاصی</p>
    </body>
    </html>
    """

@app.route("/healthz")
def health():
    return "OK"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
