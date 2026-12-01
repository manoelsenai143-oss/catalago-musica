from flask import Flask, jsonify, request, render_template, redirect, url_for, send_file
from psycopg2.extras import RealDictCursor
from database import criar_conexao
from psycopg2.errors import UniqueViolation
from create_pdf_albuns import criar_pdf_albuns
from create_pdf_generos import criar_pdf_generos
from create_pdf_musicas_geral import criar_pdf_musicas_geral
from create_pdf_musicos import criar_pdf_musicos
from create_pdf_usuarios import criar_pdf_usuarios
import spotipy
from spotipy.oauth2 import SpotifyClientCredentials
from create_pdf_playlists import criar_pdf_playlists
import os



app = Flask(__name__)


@app.route('/')
def pagina_escolha_login():
    return render_template('login.html')

@app.route('/logout')
def logout():
    return redirect('/')


auth_manager = SpotifyClientCredentials(
    client_id=os.environ.get('SPOTIPY_CLIENT_ID'),
    client_secret=os.environ.get('SPOTIPY_CLIENT_SECRET')
)
sp = spotipy.Spotify(auth_manager=auth_manager)


@app.route('/pesquisar-spotify', methods=['GET', 'POST'])
def pesquisar_spotify():
    resultados = []
    if request.method == 'POST':
        termo = request.form.get('termo')
        if termo:
            # Vai buscar músicas à API do Spotify
            dados = sp.search(q=termo, limit=5, type='track')
            for item in dados['tracks']['items']:
                resultados.append({
                    'titulo': item['name'],
                    'artista': item['artists'][0]['name'],
                    'album': item['album']['name'],
                    'capa': item['album']['images'][0]['url'] if item['album']['images'] else '',
                    'link_spotify': item['external_urls']['spotify']
                })

    return render_template('pesquisar_spotify.html', resultados=resultados)

@app.route('/exportar-albuns-pdf')
def exportar_albuns_pdf():
    # 1. Vai buscar os dados dos álbuns à base de dados PostgreSQL
    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)
    cursor.execute("""
        SELECT a.id_album, a.nome_album, ar.nome_artista AS artista, a.ano_album 
        FROM "ALBUM" a 
        JOIN "ARTISTA" ar ON a.id_artista = ar.id_artista
    """)
    albuns = cursor.fetchall()
    cursor.close()
    conexao.close()

    # 2. Chama a função que gera o PDF (certifica-te de ter uma função para álbuns)
    arquivo_pdf = criar_pdf_albuns(albuns)

    # 3. Envia o ficheiro PDF gerado para download no navegador
    return send_file(
        arquivo_pdf,
        mimetype='application/pdf',
        as_attachment=True,
        download_name='relatorio_albuns.pdf'
    )

@app.route('/exportar-generos-pdf')
def exportar_generos_pdf():
    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)
    cursor.execute('SELECT id_genero, nome_genero FROM "GENERO" ORDER BY id_genero ASC')
    generos = cursor.fetchall()
    cursor.close()
    conexao.close()

    arquivo_pdf = criar_pdf_generos(generos)

    return send_file(
        arquivo_pdf,
        mimetype='application/pdf',
        as_attachment=True,
        download_name='relatorio_generos.pdf'
    )

@app.route('/exportar-musicas-geral-pdf')
def exportar_musicas_geral_pdf():
    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)
    cursor.execute("""
        SELECT 
            m.id_musica AS id,
            m.titulo,
            m."duração" AS duracao,
            COALESCE(art.nome_artista, art_direto.nome_artista, mus.nome, 'Desconhecido') AS artista,
            COALESCE(al.nome_album, 'Sem Álbum') AS album,
            g.nome_genero AS genero
        FROM "MUSICA" m
        LEFT JOIN "ALBUM" al ON m.id_album = al.id_album
        LEFT JOIN "ARTISTA" art ON al.id_artista = art.id_artista
        LEFT JOIN "ARTISTA" art_direto ON m.id_artista = art_direto.id_artista
        LEFT JOIN musicos mus ON m.id_artista = mus.id
        JOIN "GENERO" g ON m.id_genero = g.id_genero
        ORDER BY m.id_musica ASC
    """)
    musicas = cursor.fetchall()
    cursor.close()
    conexao.close()

    arquivo_pdf = criar_pdf_musicas_geral(musicas)

    return send_file(
        arquivo_pdf,
        mimetype='application/pdf',
        as_attachment=True,
        download_name='relatorio_musicas_geral.pdf'
    )

@app.route('/exportar-musicos-pdf')
def exportar_musicos_pdf():
    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)
    cursor.execute('SELECT id, nome, cpf FROM musicos ORDER BY id ASC')
    musicos = cursor.fetchall()
    cursor.close()
    conexao.close()

    arquivo_pdf = criar_pdf_musicos(musicos)

    return send_file(
        arquivo_pdf,
        mimetype='application/pdf',
        as_attachment=True,
        download_name='relatorio_musicos.pdf'
    )


@app.route('/exportar-usuarios-pdf')
def exportar_usuarios_pdf():
    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)
    cursor.execute('SELECT id, nome_usuario, email FROM "USUARIO" ORDER BY id ASC')
    usuarios = cursor.fetchall()
    cursor.close()
    conexao.close()

    arquivo_pdf = criar_pdf_usuarios(usuarios)

    return send_file(
        arquivo_pdf,
        mimetype='application/pdf',
        as_attachment=True,
        download_name='relatorio_usuarios.pdf'
    )

@app.route('/admin/playlists/exportar-pdf')
def admin_exportar_playlists_pdf():
    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)

    cursor.execute('''
        SELECT 
            p.id_playlist, 
            p.nome_playlist, 
            u.nome_usuario AS criador,
            COUNT(pm.id_musica) AS total_musicas
        FROM "PLAYLIST" p
        JOIN "USUARIO" u ON p.id_usuario = u.id
        LEFT JOIN "PLAYLIST_MUSICA" pm ON p.id_playlist = pm.id_playlist
        GROUP BY p.id_playlist, p.nome_playlist, u.nome_usuario
        ORDER BY p.id_playlist ASC
    ''')
    playlists = cursor.fetchall()
    cursor.close()
    conexao.close()

    pdf_buffer = criar_pdf_playlists(playlists)

    return send_file(
        pdf_buffer,
        as_attachment=True,
        download_name="relatorio_playlists.pdf",
        mimetype="application/pdf"
    )



@app.route('/login/admin', methods=['GET', 'POST'])
def login_admin_page():
    erro = None
    if request.method == 'POST':
        email = request.form.get('usuario')  # O input do formulário continua a enviar o valor
        senha = request.form.get('senha')

        conexao = criar_conexao()
        cursor = conexao.cursor(cursor_factory=RealDictCursor)

        # Procura o administrador na tabela do Neon
        cursor.execute("""
            SELECT * FROM "ADMIN" WHERE email = %s AND senha = %s
        """, (email, senha))
        admin = cursor.fetchone()

        cursor.close()
        conexao.close()

        if admin:
            return redirect(url_for('admin_home'))
        else:
            erro = "Email ou senha de administrador incorretos."

    return render_template('login_admin.html', erro=erro)




@app.route('/admin/home', methods=['GET'])
def admin_home():
    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)

    cursor.execute('SELECT COUNT(*) AS total FROM "USUARIO"')
    total_usuarios = cursor.fetchone()['total']

    cursor.execute('SELECT COUNT(*) AS total FROM musicos')
    total_musicos = cursor.fetchone()['total']

    cursor.execute('SELECT COUNT(*) AS total FROM "MUSICA"')
    total_musicas = cursor.fetchone()['total']

    cursor.execute('SELECT COUNT(*) AS total FROM "ALBUM"')
    total_albuns = cursor.fetchone()['total']

    cursor.close()
    conexao.close()

    return render_template(
        'admin_home.html',
        total_usuarios=total_usuarios,
        total_musicos=total_musicos,
        total_musicas=total_musicas,
        total_albuns=total_albuns
    )





# Listar e Adicionar Gêneros
@app.route('/admin/generos', methods=['GET', 'POST'])
def admin_gerenciar_generos():
    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)

    if request.method == 'POST':
        nome_genero = request.form.get('nome_genero')
        if nome_genero:
            cursor.execute('INSERT INTO "GENERO" (nome_genero) VALUES (%s)', (nome_genero,))
            conexao.commit()

        cursor.close()
        conexao.close()
        return redirect(url_for('admin_gerenciar_generos'))

    cursor.execute('SELECT * FROM "GENERO" ORDER BY id_genero ASC')
    generos = cursor.fetchall()

    cursor.close()
    conexao.close()

    return render_template('admin_generos.html', generos=generos)

# Excluir Gênero
@app.route('/admin/generos/excluir/<int:id_genero>', methods=['POST'])
def admin_excluir_genero(id_genero):
    conexao = criar_conexao()
    cursor = conexao.cursor()

    try:
        # Opcional: Se quiseres apagar as músicas associadas a este género antes de apagar o género:
        # 1. Apaga as ligações nas playlists das músicas deste género
        cursor.execute("""
            DELETE FROM "PLAYLIST_MUSICA" 
            WHERE id_musica IN (SELECT id_musica FROM "MUSICA" WHERE id_genero = %s)
        """, (id_genero,))

        # 2. Apaga as músicas que pertencem a este género
        cursor.execute('DELETE FROM "MUSICA" WHERE id_genero = %s', (id_genero,))

        # 3. Agora apaga o género com segurança
        cursor.execute('DELETE FROM "GENERO" WHERE id_genero = %s', (id_genero,))

        conexao.commit()
    except Exception as e:
        conexao.rollback()
        print(f"Erro ao excluir gênero: {e}")
    finally:
        cursor.close()
        conexao.close()

    return redirect(url_for('admin_gerenciar_generos'))



@app.route('/admin/usuarios', methods=['GET'])
def admin_listar_usuarios():
    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)
    cursor.execute('SELECT * FROM "USUARIO" ORDER BY id ASC')
    usuarios = cursor.fetchall()
    cursor.close()
    conexao.close()
    return render_template('admin_usuarios.html', usuarios=usuarios)


@app.route('/admin/usuarios/excluir/<int:usuario_id>', methods=['POST'])
def admin_excluir_usuario(usuario_id):
    conexao = criar_conexao()
    cursor = conexao.cursor()
    try:
        # Apaga primeiro as playlists do utilizador e as músicas associadas a elas
        cursor.execute('SELECT id_playlist FROM "PLAYLIST" WHERE id_usuario = %s', (usuario_id,))
        playlists = cursor.fetchall()
        for p in playlists:
            id_p = p['id_playlist'] if isinstance(p, dict) else p[0]
            cursor.execute('DELETE FROM "PLAYLIST_MUSICA" WHERE id_playlist = %s', (id_p,))

        cursor.execute('DELETE FROM "PLAYLIST" WHERE id_usuario = %s', (usuario_id,))
        cursor.execute('DELETE FROM "USUARIO" WHERE id = %s', (usuario_id,))
        conexao.commit()
    except Exception as e:
        conexao.rollback()
        print(f"Erro ao excluir utilizador: {e}")
    finally:
        cursor.close()
        conexao.close()
    return redirect(url_for('admin_listar_usuarios'))


# ==================== GESTÃO DE MÚSICOS PELO ADMIN ====================

@app.route('/admin/musicos', methods=['GET'])
def admin_listar_musicos():
    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)
    cursor.execute('SELECT * FROM musicos ORDER BY id ASC')
    musicos = cursor.fetchall()
    cursor.close()
    conexao.close()
    return render_template('admin_musicos.html', musicos=musicos)


@app.route('/admin/musicos/excluir/<int:musico_id>', methods=['POST'])
def admin_excluir_musico(musico_id):
    conexao = criar_conexao()
    cursor = conexao.cursor()
    try:
        # Apagar álbuns, músicas e registo de artista associados ao músico
        cursor.execute('SELECT id_album FROM "ALBUM" WHERE id_artista = %s', (musico_id,))
        albuns = cursor.fetchall()
        for a in albuns:
            id_a = a['id_album'] if isinstance(a, dict) else a[0]
            cursor.execute('SELECT id_musica FROM "MUSICA" WHERE id_album = %s', (id_a,))
            musicas_album = cursor.fetchall()
            for m in musicas_album:
                id_m = m['id_musica'] if isinstance(m, dict) else m[0]
                cursor.execute('DELETE FROM "PLAYLIST_MUSICA" WHERE id_musica = %s', (id_m,))
            cursor.execute('DELETE FROM "MUSICA" WHERE id_album = %s', (id_a,))

        cursor.execute('DELETE FROM "ALBUM" WHERE id_artista = %s', (musico_id,))
        cursor.execute('DELETE FROM "MUSICA" WHERE id_artista = %s', (musico_id,))
        cursor.execute('DELETE FROM "ARTISTA" WHERE id_artista = %s', (musico_id,))
        cursor.execute('DELETE FROM musicos WHERE id = %s', (musico_id,))

        conexao.commit()
    except Exception as e:
        conexao.rollback()
        print(f"Erro ao excluir músico: {e}")
    finally:
        cursor.close()
        conexao.close()
    return redirect(url_for('admin_listar_musicos'))


@app.route('/admin/musicas', methods=['GET'])
def admin_listar_todas_musicas():
    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)

    # Reutiliza a query robusta com COALESCE para garantir a resolução correta do artista
    cursor.execute("""
        SELECT 
            m.id_musica AS id,
            m.titulo,
            m."duração" AS duracao,
            COALESCE(art.nome_artista, art_direto.nome_artista, mus.nome, 'Desconhecido') AS artista,
            COALESCE(al.nome_album, 'Sem Álbum') AS album,
            g.nome_genero AS genero
        FROM "MUSICA" m
        LEFT JOIN "ALBUM" al ON m.id_album = al.id_album
        LEFT JOIN "ARTISTA" art ON al.id_artista = art.id_artista
        LEFT JOIN "ARTISTA" art_direto ON m.id_artista = art_direto.id_artista
        LEFT JOIN musicos mus ON m.id_artista = mus.id
        JOIN "GENERO" g ON m.id_genero = g.id_genero
        ORDER BY m.id_musica ASC
    """)
    musicas = cursor.fetchall()
    cursor.close()
    conexao.close()

    return render_template('admin_musicas_geral.html', musicas=musicas)


@app.route('/admin/musicas/excluir/<int:musica_id>', methods=['POST'])
def admin_excluir_musica_global(musica_id):
    conexao = criar_conexao()
    cursor = conexao.cursor()
    try:
        # Apaga primeiro das playlists para evitar erros de chave estrangeira
        cursor.execute('DELETE FROM "PLAYLIST_MUSICA" WHERE id_musica = %s', (musica_id,))
        # Remove a música
        cursor.execute('DELETE FROM "MUSICA" WHERE id_musica = %s', (musica_id,))
        conexao.commit()
    except Exception as e:
        conexao.rollback()
        print(f"Erro ao excluir música pelo admin: {e}")
    finally:
        cursor.close()
        conexao.close()

    return redirect(url_for('admin_listar_todas_musicas'))


@app.route('/admin/albuns', methods=['GET'])
def admin_listar_todos_albuns():
    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)

    cursor.execute("""
        SELECT 
            al.id_album,
            al.nome_album,
            al.ano_album,
            COALESCE(art.nome_artista, mus.nome, 'Desconhecido') AS artista
        FROM "ALBUM" al
        LEFT JOIN "ARTISTA" art ON al.id_artista = art.id_artista
        LEFT JOIN musicos mus ON al.id_artista = mus.id
        ORDER BY al.id_album ASC
    """)
    albuns = cursor.fetchall()
    cursor.close()
    conexao.close()

    return render_template('admin_albuns_geral.html', albuns=albuns)


@app.route('/admin/albuns/excluir/<int:id_album>', methods=['POST'])
def admin_excluir_album_global(id_album):
    conexao = criar_conexao()
    cursor = conexao.cursor()
    try:
        # 1. Encontra todas as músicas associadas a este álbum
        cursor.execute('SELECT id_musica FROM "MUSICA" WHERE id_album = %s', (id_album,))
        musicas_album = cursor.fetchall()

        # 2. Apaga as ligações nas playlists para evitar erros de chave estrangeira
        for musica in musicas_album:
            id_musica = musica['id_musica'] if isinstance(musica, dict) else musica[0]
            cursor.execute('DELETE FROM "PLAYLIST_MUSICA" WHERE id_musica = %s', (id_musica,))

        # 3. Apaga as músicas do álbum
        cursor.execute('DELETE FROM "MUSICA" WHERE id_album = %s', (id_album,))

        # 4. Apaga o álbum
        cursor.execute('DELETE FROM "ALBUM" WHERE id_album = %s', (id_album,))

        conexao.commit()
    except Exception as e:
        conexao.rollback()
        print(f"Erro ao excluir álbum pelo admin: {e}")
    finally:
        cursor.close()
        conexao.close()

    return redirect(url_for('admin_listar_todos_albuns'))


@app.route('/admin/playlists')
def admin_listar_playlists():
    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)

    cursor.execute('''
        SELECT 
            p.id_playlist, 
            p.nome_playlist, 
            u.nome_usuario AS criador,
            u.email AS email_criador,
            COUNT(pm.id_musica) AS total_musicas
        FROM "PLAYLIST" p
        JOIN "USUARIO" u ON p.id_usuario = u.id
        LEFT JOIN "PLAYLIST_MUSICA" pm ON p.id_playlist = pm.id_playlist
        GROUP BY p.id_playlist, p.nome_playlist, u.nome_usuario, u.email
        ORDER BY p.id_playlist DESC
    ''')
    playlists = cursor.fetchall()

    cursor.close()
    conexao.close()

    return render_template('admin_playlists.html', playlists=playlists)




# 2. APAGAR PLAYLIST (ADMIN)
@app.route('/admin/playlists/apagar/<int:id_playlist>', methods=['POST'])
def admin_apagar_playlist(id_playlist):
    conexao = criar_conexao()
    cursor = conexao.cursor()

    # Remove primeiro as músicas associadas à playlist (para evitar erro de chave estrangeira)
    cursor.execute('DELETE FROM "PLAYLIST_MUSICA" WHERE id_playlist = %s', (id_playlist,))
    # Remove a playlist
    cursor.execute('DELETE FROM "PLAYLIST" WHERE id_playlist = %s', (id_playlist,))

    conexao.commit()
    cursor.close()
    conexao.close()

    return redirect(url_for('admin_listar_playlists'))


@app.route('/login/musico', methods=['GET', 'POST'])
def login_musico():
    erro = None
    if request.method == 'POST':
        cpf = request.form['cpf']
        senha = request.form['senha']

        conexao = criar_conexao()
        cursor = conexao.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT id, nome
            FROM musicos
            WHERE cpf = %s AND senha = %s
        """, (cpf, senha))
        musico = cursor.fetchone()
        cursor.close()
        conexao.close()

        if musico:
            # Redireciona para a home do músico passando o ID diretamente na URL (sem session)
            return redirect(url_for('musico_home', musico_id=musico['id']))
        else:
            erro = "CPF ou senha incorretos."

    return render_template('login_musico.html', erro=erro)


@app.route('/cadastrar_musico', methods=['GET', 'POST'])
def cadastrar_musico():
    erro = None
    if request.method == 'POST':
        nome = request.form['nome']
        cpf = request.form['cpf']
        senha = request.form['senha']

        conexao = criar_conexao()
        cursor = conexao.cursor(cursor_factory=RealDictCursor)

        try:
            # 1. Tenta inserir na tabela musicos e obter o ID gerado
            cursor.execute("""
                INSERT INTO musicos (nome, cpf, senha)
                VALUES (%s, %s, %s)
                RETURNING id
            """, (nome, cpf, senha))

            novo_id = cursor.fetchone()['id']

            # 2. Insere na tabela ARTISTA com o mesmo ID
            cursor.execute("""
                INSERT INTO "ARTISTA" (id_artista, nome_artista)
                OVERRIDING SYSTEM VALUE
                VALUES (%s, %s)
            """, (novo_id, nome))

            conexao.commit()
            return redirect(url_for('login_musico'))

        except UniqueViolation as e:
            conexao.rollback()  # Anula a transação pendente em caso de erro

            # Verifica qual foi a restrição violada para exibir a mensagem correta
            if 'unique_nome_musico' in str(e):
                erro = "Este nome de músico já está em uso. Escolha outro."
            else:
                erro = "Este CPF já está cadastrado."

        finally:
            cursor.close()
            conexao.close()

    return render_template("cadastrar_musico.html", erro=erro)


@app.route('/musico/home/<int:musico_id>', methods=['GET', 'POST'])
def musico_home(musico_id):
    return render_template('musico_home.html', musico_id=musico_id)


@app.route('/musico/musicas/<int:musico_id>')
def musico_listar_musicas(musico_id):
    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)

    cursor.execute('''
        SELECT m.id_musica AS id, m.titulo, m."duração" AS duracao, m.capa_url, m.spotify_url, 
               a.nome_album AS album, g.nome_genero AS genero 
        FROM "MUSICA" m
        LEFT JOIN "ALBUM" a ON m.id_album = a.id_album
        LEFT JOIN "GENERO" g ON m.id_genero = g.id_genero
        WHERE m.id_artista = %s
        ORDER BY m.id_musica DESC
    ''', (musico_id,))

    musicas = cursor.fetchall()

    cursor.close()
    conexao.close()

    return render_template('musico_listar.html', musico_id=musico_id, musicas=musicas)


@app.route('/musico/cadastrar_musica/<int:musico_id>', methods=['GET', 'POST'])
def musico_cadastrar_musica(musico_id):
    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)

    # 🚀 GARANTIR GÊNEROS PADRÃO REAIS AUTOMATICAMENTE NO NEON
    generos_padrao = ['Trap', 'Hip Hop', 'Rap', 'Pop', 'Funk', 'R&B', 'Rock', 'Eletrônica', 'Sertanejo']
    for nome_gen in generos_padrao:
        cursor.execute(
            'SELECT id_genero FROM "GENERO" WHERE LOWER(nome_genero) = LOWER(%s)',
            (nome_gen,)
        )
        if not cursor.fetchone():
            cursor.execute(
                'INSERT INTO "GENERO" (nome_genero) VALUES (%s)',
                (nome_gen,)
            )
    conexao.commit()

    if request.method == 'POST':
        titulo = request.form.get('titulo')
        duracao = request.form.get('duracao')
        id_album = request.form.get('id_album') or None
        id_genero = request.form.get('id_genero') or None
        album_spotify = request.form.get('album_spotify')
        capa_url = request.form.get('capa_url') or None
        spotify_url = request.form.get('spotify_url') or None

        # Recebe também o nome do gênero que veio do Spotify
        genero_spotify = request.form.get('genero_spotify')

        # Verificar se o músico já cadastrou uma música com o mesmo título exato
        cursor.execute(
            'SELECT id_musica FROM "MUSICA" WHERE LOWER(titulo) = LOWER(%s) AND id_artista = %s',
            (titulo, musico_id)
        )
        musica_existente = cursor.fetchone()

        if musica_existente:
            cursor.execute('SELECT * FROM "ALBUM" WHERE id_artista = %s', (musico_id,))
            albuns = cursor.fetchall()

            cursor.execute('SELECT * FROM "GENERO"')
            generos = cursor.fetchall()

            cursor.close()
            conexao.close()

            return render_template(
                'cadastrar_musica.html',
                musico_id=musico_id,
                albuns=albuns,
                generos=generos,
                resultados_spotify=[],
                erro="Já tens uma música cadastrada com este título!"
            )

        # 1. CRIAR/VERIFICAR ÁLBUM AUTOMATICAMENTE
        if not id_album and album_spotify:
            album_spotify = album_spotify.replace('✨ Criar Álbum do Spotify: ', '').strip()

            cursor.execute(
                'SELECT id_album FROM "ALBUM" WHERE LOWER(nome_album) = LOWER(%s) AND id_artista = %s',
                (album_spotify, musico_id)
            )
            album_db = cursor.fetchone()

            if album_db:
                id_album = album_db['id_album']
            else:
                cursor.execute(
                    'INSERT INTO "ALBUM" (nome_album, ano_album, id_artista) VALUES (%s, %s, %s) RETURNING id_album',
                    (album_spotify, 2026, musico_id)
                )
                novo_album = cursor.fetchone()
                id_album = novo_album['id_album']
                conexao.commit()

        # 2. CRIAR/VERIFICAR GÊNERO AUTOMATICAMENTE
        if not id_genero and genero_spotify:
            genero_spotify = genero_spotify.strip()

            cursor.execute(
                'SELECT id_genero FROM "GENERO" WHERE LOWER(nome_genero) = LOWER(%s)',
                (genero_spotify,)
            )
            genero_db = cursor.fetchone()

            if genero_db:
                id_genero = genero_db['id_genero']
            else:
                cursor.execute(
                    'INSERT INTO "GENERO" (nome_genero) VALUES (%s) RETURNING id_genero',
                    (genero_spotify,)
                )
                novo_genero = cursor.fetchone()
                id_genero = novo_genero['id_genero']
                conexao.commit()

        # Insere a música com todas as informações prontas
        cursor.execute('''
                       INSERT INTO "MUSICA" (titulo, "duração", id_album, id_genero, id_artista, capa_url, spotify_url)
                       VALUES (%s, %s, %s, %s, %s, %s, %s)
                       ''', (titulo, duracao, id_album, id_genero, musico_id, capa_url, spotify_url))

        conexao.commit()
        cursor.close()
        conexao.close()

        return redirect(url_for('musico_listar_musicas', musico_id=musico_id))

    # Método GET: pesquisa Spotify, carregar álbuns e gêneros
    termo_spotify = request.args.get('busca_spotify')
    resultados_spotify = []

    if termo_spotify:
        pesquisa = sp.search(q=termo_spotify, type='track', limit=5)
        for item in pesquisa['tracks']['items']:
            ms = item['duration_ms']
            segundos = (ms // 1000) % 60
            minutos = (ms // (1000 * 60)) % 60
            duracao_formatada = f"{minutos:02d}:{segundos:02d}"

            genero_spotify = ""
            if item['artists']:
                artista_id = item['artists'][0]['id']
                info_artista = sp.artist(artista_id)
                generos_lista = info_artista.get('genres', [])
                if generos_lista:
                    genero_spotify = generos_lista[0].capitalize()

            resultados_spotify.append({
                'titulo': item['name'],
                'artista': item['artists'][0]['name'],
                'duracao': duracao_formatada,
                'capa': item['album']['images'][0]['url'] if item['album']['images'] else '',
                'album': item['album']['name'],
                'link_spotify': item['external_urls'].get('spotify', ''),
                'genero': genero_spotify
            })

    cursor.execute('SELECT * FROM "ALBUM" WHERE id_artista = %s', (musico_id,))
    albuns = cursor.fetchall()

    cursor.execute('SELECT * FROM "GENERO"')
    generos = cursor.fetchall()

    cursor.close()
    conexao.close()

    return render_template(
        'cadastrar_musica.html',
        musico_id=musico_id,
        albuns=albuns,
        generos=generos,
        resultados_spotify=resultados_spotify
    )




@app.route('/musico/albuns/novo/<int:musico_id>', methods=['GET', 'POST'])
def musico_cadastrar_album(musico_id):
    if request.method == 'POST':
        nome_album = request.form['nome_album']
        ano_album = request.form['ano_album']

        conexao = criar_conexao()
        cursor = conexao.cursor()

        cursor.execute("""
            INSERT INTO "ALBUM" (nome_album, ano_album, id_artista)
            VALUES (%s, %s, %s)
        """, (nome_album, ano_album, musico_id))

        conexao.commit()
        cursor.close()
        conexao.close()

        return redirect(url_for('musico_listar_albuns', musico_id=musico_id))

    return render_template("musico_cadastrar_album.html", musico_id=musico_id)




@app.route('/musico/albuns/<int:musico_id>', methods=['GET'])
def musico_listar_albuns(musico_id):
    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)

    cursor.execute("""
        SELECT a.id_album, a.id_album AS id, 
               REPLACE(a.nome_album, '✨ Criar Álbum do Spotify: ', '') AS nome_album, 
               a.ano_album, 
               MAX(m.capa_url) AS capa_url,
               COUNT(m.id_musica) AS total_musicas
        FROM "ALBUM" a
        LEFT JOIN "MUSICA" m ON a.id_album = m.id_album
        WHERE a.id_artista = %s 
        GROUP BY a.id_album, a.nome_album, a.ano_album
        ORDER BY a.id_album ASC
    """, (musico_id,))

    albuns = cursor.fetchall()
    cursor.close()
    conexao.close()

    return render_template('musico_listar_albuns.html', albuns=albuns, musico_id=musico_id)



@app.route('/musico/albuns/editar/<int:musico_id>/<int:id_album>', methods=['GET', 'POST'])
def atualizar_album(musico_id, id_album):
    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)

    if request.method == 'POST':
        nome_album = request.form['nome_album']
        ano_album = request.form['ano_album']

        # Atualiza o álbum garantindo que pertence a este artista
        cursor.execute(
            '''UPDATE "ALBUM" 
               SET nome_album = %s, ano_album = %s 
               WHERE id_album = %s AND id_artista = %s''',
            (nome_album, ano_album, id_album, musico_id)
        )
        conexao.commit()
        cursor.close()
        conexao.close()

        return redirect(url_for('musico_listar_albuns', musico_id=musico_id))

    # GET: Buscar dados atuais do álbum para preencher o formulário
    cursor.execute('SELECT * FROM "ALBUM" WHERE id_album = %s AND id_artista = %s', (id_album, musico_id))
    album = cursor.fetchone()

    cursor.close()
    conexao.close()

    return render_template('editar_album.html', album=album, musico_id=musico_id)



@app.route('/musico/albuns/excluir/<int:musico_id>/<int:id_album>', methods=['POST'])
def musico_excluir_album(musico_id, id_album):
    conexao = criar_conexao()
    cursor = conexao.cursor()

    try:
        # 1. Encontra todas as músicas que pertencem a este álbum
        cursor.execute('SELECT id_musica FROM "MUSICA" WHERE id_album = %s', (id_album,))
        musicas_album = cursor.fetchall()

        # 2. Para cada música do álbum, apaga primeiro as ligações na tabela "PLAYLIST_MUSICA"
        for musica in musicas_album:
            id_musica = musica['id_musica'] if isinstance(musica, dict) else musica[0]
            cursor.execute('DELETE FROM "PLAYLIST_MUSICA" WHERE id_musica = %s', (id_musica,))

        # 3. Agora já podes apagar as músicas associadas a este álbum
        cursor.execute('DELETE FROM "MUSICA" WHERE id_album = %s', (id_album,))

        # 4. Por fim, apaga o álbum com segurança
        cursor.execute('DELETE FROM "ALBUM" WHERE id_album = %s AND id_artista = %s', (id_album, musico_id))

        conexao.commit()
    except Exception as e:
        conexao.rollback()
        print(f"Erro ao excluir álbum: {e}")
    finally:
        cursor.close()
        conexao.close()

    return redirect(url_for('musico_listar_albuns', musico_id=musico_id))



@app.route('/musico/musicas/excluir/<int:musico_id>/<int:id_musica>', methods=['POST'])
def musico_excluir_musica(musico_id, id_musica):
    conexao = criar_conexao()
    cursor = conexao.cursor()

    try:
        # 1. Apaga primeiro as associações desta música nas playlists
        cursor.execute('DELETE FROM "PLAYLIST_MUSICA" WHERE id_musica = %s', (id_musica,))

        # 2. Agora apaga a música com segurança
        cursor.execute('DELETE FROM "MUSICA" WHERE id_musica = %s', (id_musica,))

        conexao.commit()
    except Exception as e:
        conexao.rollback()
        print(f"Erro ao excluir música: {e}")
    finally:
        cursor.close()
        conexao.close()

    return redirect(url_for('musico_listar_musicas', musico_id=musico_id))



@app.route('/musico/musicas/editar/<int:musico_id>/<int:id_musica>', methods=['GET', 'POST'])
def atualizar_musico(musico_id, id_musica):
    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)

    if request.method == 'POST':
        novo_titulo = request.form['titulo']
        novo_genero = request.form['id_genero']
        novo_album = request.form['id_album'] if request.form['id_album'] else None

        cursor.execute(
            '''UPDATE "MUSICA" 
               SET titulo = %s, id_genero = %s, id_album = %s 
               WHERE id_musica = %s AND id_artista = %s''',
            (novo_titulo, novo_genero, novo_album, id_musica, musico_id)
        )
        conexao.commit()
        cursor.close()
        conexao.close()

        return redirect(url_for('musico_listar_musicas', musico_id=musico_id))

    # GET: Buscar dados atuais da música
    cursor.execute('SELECT * FROM "MUSICA" WHERE id_musica = %s AND id_artista = %s', (id_musica, musico_id))
    musica = cursor.fetchone()

    cursor.execute('SELECT id_genero, nome_genero FROM "GENERO" ORDER BY id_genero ASC')
    generos = cursor.fetchall()

    cursor.execute('SELECT id_album, nome_album FROM "ALBUM" WHERE id_artista = %s', (musico_id,))
    albuns = cursor.fetchall()

    cursor.close()
    conexao.close()

    return render_template('editar_musica.html', musica=musica, generos=generos, albuns=albuns, musico_id=musico_id)



@app.route('/login/usuario', methods=['GET', 'POST'])
def login_usuario():
    erro = None
    if request.method == 'POST':
        email = request.form.get('email')
        senha = request.form.get('senha')

        conexao = criar_conexao()
        cursor = conexao.cursor(cursor_factory=RealDictCursor)

        # Procura o utilizador pelo email e senha
        cursor.execute("""
            SELECT * FROM "USUARIO" WHERE email = %s AND senha = %s
        """, (email, senha))

        usuario = cursor.fetchone()

        cursor.close()
        conexao.close()

        if usuario:
            # SUCESSO: O utilizador existe!
            # Vais buscar o ID dele (ex: usuario['id']) e passas no url_for:
            return redirect(url_for('usuario_home', usuario_id=usuario['id']))
        else:
            erro = "Email ou senha incorretos."

    return render_template("login_usuario.html", erro=erro)


# 1 - Cadastrar usuário
@app.route('/cadastrar_usuario', methods=['GET', 'POST'])
def cadastrar_usuario():
    erro = None
    if request.method == 'POST':
        nome = request.form['nome_usuario']
        email = request.form['email']
        senha = request.form['senha']

        conexao = criar_conexao()
        cursor = conexao.cursor(cursor_factory=RealDictCursor)

        # Verifica APENAS se o email já existe na base de dados
        cursor.execute("""
            SELECT * FROM "USUARIO" 
            WHERE email = %s
        """, (email,))

        usuario_existente = cursor.fetchone()

        if usuario_existente:
            erro = "Este email já está a ser utilizado por outra conta."
            cursor.close()
            conexao.close()
        else:
            # Se o email for único, permite o cadastro (mesmo que o nome seja igual)
            cursor.execute("""
                INSERT INTO "USUARIO" (nome_usuario, email, senha)
                VALUES (%s, %s, %s)
            """, (nome, email, senha))

            conexao.commit()
            cursor.close()
            conexao.close()

            return redirect(url_for('login_usuario'))

    return render_template("cadastrar_usuario.html", erro=erro)


@app.route('/usuario/<int:usuario_id>/home')
def usuario_home(usuario_id):
    # Envia o usuario_id para o HTML do painel
    return render_template("usuario_home.html", usuario_id=usuario_id)

# 3 - Cadastrar música
@app.route('/musicas/novo', methods=['GET', 'POST'])
def cadastrar_musica():
    if request.method == 'POST':
        titulo = request.form['titulo']
        duracao = request.form['duracao']

        # A forma curta e direta de tratar o campo do álbum
        id_album_raw = request.form.get('id_album')
        id_album = int(id_album_raw) if id_album_raw else None

        id_genero = request.form['id_genero']

        conexao = criar_conexao()
        cursor = conexao.cursor()

        # Se o utilizador preencheu um álbum, verifica se ele realmente existe
        if id_album is not None:
            cursor.execute('SELECT id_album FROM "ALBUM" WHERE id_album = %s', (id_album,))
            if not cursor.fetchone():
                cursor.close()
                conexao.close()

                # Busca os géneros novamente para recarregar a página sem quebrar
                conexao_gen = criar_conexao()
                cursor_gen = conexao_gen.cursor()
                cursor.execute('SELECT id_genero, nome_genero FROM "GENERO" ORDER BY id_genero ASC')
                generos = cursor_gen.fetchall()
                cursor_gen.close()
                conexao_gen.close()

                mensagem_erro = "Ops! O álbum com o ID informado não foi encontrado. Por favor, verifique o número ou deixe em branco."
                return render_template("cadastrar_musica.html", generos=generos, erro=mensagem_erro)

        # Se estiver tudo certo, guarda a música
        cursor.execute("""
            INSERT INTO "MUSICA" (titulo, "duração", id_album, id_genero)
            VALUES (%s, %s, %s, %s)
        """, (titulo, duracao, id_album, id_genero))

        conexao.commit()
        cursor.close()
        conexao.close()

        return redirect(url_for('listar_musicas'))

    # Parte do GET para carregar os géneros no <select>
    conexao = criar_conexao()
    cursor = conexao.cursor()
    cursor.execute('SELECT id_genero, nome_genero FROM "GENERO"')
    generos = cursor.fetchall()
    cursor.close()
    conexao.close()

    return render_template("cadastrar_musica.html", generos=generos)

# 4 - Listar músicas (com JOINs e RealDictCursor para retornar nomes legíveis)


@app.route('/musicas', methods=['GET'])
def listar_musicas():
    usuario_id = request.args.get('usuario_id')

    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)

    cursor.execute("""
        SELECT 
            m.id_musica AS id,
            m.titulo,
            m."duração" AS duracao,
            COALESCE(art.nome_artista, art_direto.nome_artista, mus.nome, 'Desconhecido') AS artista,
            COALESCE(REPLACE(al.nome_album, '✨ Criar Álbum do Spotify: ', ''), 'Sem Álbum') AS album,
            g.nome_genero AS genero,
            m.capa_url,
            m.spotify_url
        FROM "MUSICA" m
        LEFT JOIN "ALBUM" al ON m.id_album = al.id_album
        LEFT JOIN "ARTISTA" art ON al.id_artista = art.id_artista
        LEFT JOIN "ARTISTA" art_direto ON m.id_artista = art_direto.id_artista
        LEFT JOIN musicos mus ON m.id_artista = mus.id
        JOIN "GENERO" g ON m.id_genero = g.id_genero
        ORDER BY m.id_musica ASC
    """)
    resultados = cursor.fetchall()
    cursor.close()
    conexao.close()

    return render_template("buscar_musica.html", musicas=resultados, usuario_id=usuario_id)


# 5 - Buscar música (apenas UMA versão desta rota)
@app.route('/musicas/buscar', methods=['GET'])
def buscar_musica():
    titulo = request.args.get('titulo', '')

    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)

    cursor.execute("""
        SELECT 
            m.id_musica AS id,
            m.titulo,
            m."duração" AS duracao,
            COALESCE(art.nome_artista, art_direto.nome_artista, mus.nome, 'Desconhecido') AS artista,
            COALESCE(REPLACE(al.nome_album, '✨ Criar Álbum do Spotify: ', ''), 'Sem Álbum') AS album,
            g.nome_genero AS genero,
            m.capa_url,
            m.spotify_url
        FROM "MUSICA" m
        LEFT JOIN "ALBUM" al ON m.id_album = al.id_album
        LEFT JOIN "ARTISTA" art ON al.id_artista = art.id_artista
        LEFT JOIN "ARTISTA" art_direto ON m.id_artista = art_direto.id_artista
        LEFT JOIN musicos mus ON m.id_artista = mus.id
        JOIN "GENERO" g ON m.id_genero = g.id_genero
        WHERE m.titulo ILIKE %s
        ORDER BY m.id_musica ASC
    """, (f"%{titulo}%",))

    resultados = cursor.fetchall()
    cursor.close()
    conexao.close()

    return render_template("buscar_musica.html", musicas=resultados)


@app.route('/usuario/<int:usuario_id>/cadastrar_playlist', methods=['GET'])
def cadastrar_playlist_form(usuario_id):
    return render_template("cadastrar_playlist.html", usuario_id=usuario_id)

# 8 - Criar playlist
@app.route('/usuario/<int:usuario_id>/salvar_playlist', methods=['POST'])
def criar_playlist(usuario_id):
    nome_playlist = request.form.get('nome_playlist')

    if nome_playlist:
        conexao = criar_conexao()
        cursor = conexao.cursor()

        # IMPORTANTE: Usa id_usuario aqui!
        cursor.execute("""
            INSERT INTO "PLAYLIST" (nome_playlist, id_usuario)
            VALUES (%s, %s)
        """, (nome_playlist, usuario_id))

        conexao.commit()
        cursor.close()
        conexao.close()

    return redirect(url_for('listar_playlists', usuario_id=usuario_id))

# 9 - Listar playlists
@app.route('/usuario/<int:usuario_id>/playlists')
def listar_playlists(usuario_id):
    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)

    cursor.execute('SELECT * FROM "PLAYLIST" WHERE id_usuario = %s', (usuario_id,))
    playlists = cursor.fetchall()

    cursor.close()
    conexao.close()

    return render_template("listar_playlists.html", playlists=playlists, usuario_id=usuario_id)

# 10 - Adicionar música à playlist
# 10 - Adicionar música à playlist
@app.route('/usuario/<int:usuario_id>/playlist/<int:playlist_id>/adicionar-musica', methods=['GET', 'POST'])
def adicionar_musica_playlist(usuario_id, playlist_id):
    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)

    if request.method == 'POST':
        id_musica = request.form.get('id_musica')
        if id_musica:
            cursor.execute("""
                INSERT INTO "PLAYLIST_MUSICA" (id_playlist, id_musica)
                VALUES (%s, %s)
                ON CONFLICT (id_playlist, id_musica) DO NOTHING
            """, (playlist_id, id_musica))
            conexao.commit()

        cursor.close()
        conexao.close()
        return redirect(url_for('detalhes_playlist', usuario_id=usuario_id, playlist_id=playlist_id))

    # Consulta SQL atualizada com m.capa_url para carregar as miniaturas
    cursor.execute("""
        SELECT 
            m.id_musica,
            m.titulo,
            COALESCE(ar.nome_artista, art_direto.nome_artista, mus.nome, 'Desconhecido') AS artista,
            COALESCE(al.nome_album, 'Sem Álbum') AS album,
            m.capa_url
        FROM "MUSICA" m
        LEFT JOIN "ALBUM" al ON m.id_album = al.id_album
        LEFT JOIN "ARTISTA" ar ON al.id_artista = ar.id_artista
        LEFT JOIN "ARTISTA" art_direto ON m.id_artista = art_direto.id_artista
        LEFT JOIN musicos mus ON m.id_artista = mus.id
        ORDER BY m.titulo ASC
    """)
    musicas = cursor.fetchall()

    cursor.close()
    conexao.close()

    return render_template(
        'adicionar_musica_playlist.html',
        usuario_id=usuario_id,
        playlist_id=playlist_id,
        musicas=musicas
    )


@app.route('/usuario/<int:usuario_id>/playlist/<int:playlist_id>/excluir', methods=['POST'])
def excluir_playlist(usuario_id, playlist_id):
    conexao = criar_conexao()
    cursor = conexao.cursor()

    # 1. Apaga primeiro as ligações na tabela intermédia para evitar o erro de chave estrangeira
    cursor.execute('DELETE FROM "PLAYLIST_MUSICA" WHERE id_playlist = %s', (playlist_id,))

    # 2. Apaga a playlist
    cursor.execute('DELETE FROM "PLAYLIST" WHERE id_playlist = %s AND id_usuario = %s', (playlist_id, usuario_id))

    conexao.commit()
    cursor.close()
    conexao.close()

    return redirect(url_for('listar_playlists', usuario_id=usuario_id))



@app.route('/usuario/<int:usuario_id>/playlist/<int:playlist_id>')
def detalhes_playlist(usuario_id, playlist_id):
    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)

    # 1. Busca os dados da playlist
    cursor.execute('SELECT * FROM "PLAYLIST" WHERE id_playlist = %s AND id_usuario = %s', (playlist_id, usuario_id))
    playlist = cursor.fetchone()

    if not playlist:
        cursor.close()
        conexao.close()
        return "Playlist não encontrada", 404

    # 2. Busca as músicas da playlist incluindo duração, spotify_url e capa_url!
    cursor.execute("""
        SELECT 
            m.id_musica,
            m.titulo,
            m."duração" AS duracao,
            COALESCE(g.nome_genero, 'Sem Género') AS genero,
            COALESCE(al.nome_album, 'Sem Álbum') AS album,
            COALESCE(art.nome_artista, mus.nome, 'Desconhecido') AS artista,
            m.spotify_url,
            m.capa_url
        FROM "PLAYLIST_MUSICA" pm
        JOIN "MUSICA" m ON pm.id_musica = m.id_musica
        LEFT JOIN "GENERO" g ON m.id_genero = g.id_genero
        LEFT JOIN "ALBUM" al ON m.id_album = al.id_album
        LEFT JOIN "ARTISTA" art ON m.id_artista = art.id_artista
        LEFT JOIN musicos mus ON m.id_artista = mus.id
        WHERE pm.id_playlist = %s
    """, (playlist_id,))
    musicas_playlist = cursor.fetchall()

    cursor.close()
    conexao.close()

    return render_template("detalhes_playlist.html", playlist=playlist, musicas_playlist=musicas_playlist, usuario_id=usuario_id)



@app.route('/usuario/<int:usuario_id>/playlist/<int:playlist_id>/remover-musica/<int:musica_id>', methods=['POST'])
def remover_musica_playlist(usuario_id, playlist_id, musica_id):
    conexao = criar_conexao()
    cursor = conexao.cursor()

    # Apaga apenas a associação entre esta playlist e esta música
    cursor.execute("""
        DELETE FROM "PLAYLIST_MUSICA" 
        WHERE id_playlist = %s AND id_musica = %s
    """, (playlist_id, musica_id))

    conexao.commit()
    cursor.close()
    conexao.close()

    return redirect(url_for('detalhes_playlist', usuario_id=usuario_id, playlist_id=playlist_id))


@app.route('/usuario/<int:usuario_id>/playlist/<int:playlist_id>/editar', methods=['GET', 'POST'])
def editar_playlist(usuario_id, playlist_id):
    conexao = criar_conexao()
    cursor = conexao.cursor(cursor_factory=RealDictCursor)

    if request.method == 'POST':
        novo_nome = request.form.get('nome_playlist')
        cursor.execute("""
            UPDATE "PLAYLIST" 
            SET nome_playlist = %s 
            WHERE id_playlist = %s AND id_usuario = %s
        """, (novo_nome, playlist_id, usuario_id))
        conexao.commit()
        cursor.close()
        conexao.close()
        return redirect(url_for('listar_playlists', usuario_id=usuario_id))

    # Busca os dados atuais da playlist para preencher o formulário
    cursor.execute('SELECT * FROM "PLAYLIST" WHERE id_playlist = %s AND id_usuario = %s', (playlist_id, usuario_id))
    playlist = cursor.fetchone()

    cursor.close()
    conexao.close()

    if not playlist:
        return "Playlist não encontrada", 404

    return render_template('editar_playlist.html', playlist=playlist, usuario_id=usuario_id)


def garantir_generos_padrao():
    generos_padrao = [
        'Trap', 'Hip Hop', 'Rap', 'Pop',
        'Funk', 'R&B', 'Rock', 'Eletrônica', 'Sertanejo'
    ]

    conexao = criar_conexao()
    cursor = conexao.cursor()

    for nome in generos_padrao:
        # Verifica se o género já existe (ignorando maiúsculas/minúsculas)
        cursor.execute(
            'SELECT id_genero FROM "GENERO" WHERE LOWER(nome_genero) = LOWER(%s)',
            (nome,)
        )
        if not cursor.fetchone():
            # Se não existir, insere o género limpo automaticamente no Neon
            cursor.execute(
                'INSERT INTO "GENERO" (nome_genero) VALUES (%s)',
                (nome,)
            )

    conexao.commit()
    cursor.close()
    conexao.close()



if __name__ == '__main__':
    app.run(debug=True)