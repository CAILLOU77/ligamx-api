def test_contacto_publico_apunta_al_repositorio_sin_correo(client):
    contacto = client.get('/openapi.json').json()['info']['contact']
    assert contacto == {'name': 'Liga MX API', 'url': 'https://github.com/CAILLOU77/ligamx-api'}
