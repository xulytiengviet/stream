
from vistream.api import app

def test_security_schema():
    schema=app.openapi()
    assert schema["components"]["securitySchemes"]["BearerAuth"]["scheme"]=="bearer"
    assert schema["paths"]["/v1/discover"]["post"]["security"]==[{"BearerAuth":[]}]
