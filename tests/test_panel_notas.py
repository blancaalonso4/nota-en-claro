from app.panel_notas import filas_grafico


def test_filas_con_coma_estado_y_sin_nota():
    datos = {'materias': [{'asignatura': 'Física', 'nota': 8.5, 'fase': 'acceso'}, {'asignatura': 'Historia', 'nota': '4,5', 'fase': ''},
                          {'asignatura': 'Inglés', 'nota': 5, 'fase': 'admisión'}, {'asignatura': 'Dibujo', 'nota': ''},
                          {'asignatura': 'Raro', 'nota': 'abc'}, {'asignatura': 'Once', 'nota': 11}, {'asignatura': '', 'nota': 7}]}
    filas, sin = filas_grafico(datos)
    assert [(f['asignatura'], f['nota'], f['nota_texto'], f['estado']) for f in filas] == [
        ('Física', 8.5, '8,5', 'aprobada'), ('Historia', 4.5, '4,5', 'suspensa'), ('Inglés', 5.0, '5', 'aprobada')]
    assert filas[0]['fase'] == 'acceso' and filas[1]['fase'] == 'sin fase'
    assert sin == ['Dibujo', 'Raro', 'Once']


def test_sin_datos():
    assert filas_grafico(None) == ([], []) and filas_grafico({}) == ([], [])
