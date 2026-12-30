import os, json, secrets, sqlite3
from flask import Flask, request, session, redirect, jsonify
from werkzeug.security import generate_password_hash, check_password_hash

HERE = os.path.dirname(os.path.abspath(__file__))
DB, KEY = os.path.join(HERE, 'planner.db'), os.path.join(HERE, 'secret.key')
if not os.path.exists(KEY):
    open(KEY, 'w').write(secrets.token_hex(32))

app = Flask(__name__)
app.secret_key = open(KEY).read()
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

def query(sql, args=()):
    con = sqlite3.connect(DB)
    with con:
        rows = con.execute(sql, args).fetchall()
    con.close()
    return rows

query('CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY, pw TEXT)')
query('CREATE TABLE IF NOT EXISTS data(name TEXT, k TEXT, v TEXT, PRIMARY KEY(name,k))')

# Lets the planner save to this server instead of the browser
SHIM = """<script>window.claude={use:async n=>n==='user'?{id:async()=>'me'}:{collection:()=>({
doc:k=>({set:async v=>{const r=await fetch('/api/data/'+k,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(v)});if(!r.ok)throw new Error('save failed')}}),
onSnapshot:(ok,fail)=>fetch('/api/data').then(r=>r.json()).then(o=>ok({docs:Object.entries(o).map(([id,v])=>({id,data:()=>v}))})).catch(fail)})}}</script>"""

def form(msg=''):
    return f'''<!doctype html><meta name="viewport" content="width=device-width"><title>Sign in</title>
<body style="font-family:sans-serif;background:#090b1c;color:#f7f4ea;max-width:320px;margin:60px auto;text-align:center">
<h1>2027</h1><p>{msg}</p><form method="post">
<p><input name="name" placeholder="Username" required></p>
<p><input name="pw" type="password" placeholder="Password (8+ characters)" required minlength="8"></p>
<button name="do" value="login">Sign in</button> <button name="do" value="register">Register</button></form>'''

@app.route('/', methods=['GET', 'POST'])
def home():
    if request.method == 'POST':
        name, pw = request.form['name'].strip().lower(), request.form['pw']
        row = query('SELECT pw FROM users WHERE name=?', (name,))
        if request.form['do'] == 'register':
            if row or not name or len(pw) < 8:
                return form('Name taken, or password too short.')
            query('INSERT INTO users VALUES(?,?)', (name, generate_password_hash(pw)))
        elif not row or not check_password_hash(row[0][0], pw):
            return form('Wrong username or password.')
        session['user'] = name
        return redirect('/')
    if 'user' not in session:
        return form()
    page = open(os.path.join(HERE, 'planner.html'), encoding='utf-8').read()
    return '<!doctype html><meta charset="utf-8">' + SHIM + page + '<p style="text-align:center"><a style="color:#e9b949" href="/logout">Sign out</a></p>'

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

@app.route('/api/data')
def load():
    if 'user' not in session:
        return '', 401
    return jsonify({k: json.loads(v) for k, v in query('SELECT k,v FROM data WHERE name=?', (session['user'],))})

@app.route('/api/data/<k>', methods=['PUT'])
def store(k):
    if 'user' not in session:
        return '', 401
    query('REPLACE INTO data VALUES(?,?,?)', (session['user'], k, json.dumps(request.get_json())))
    return '', 204

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000)
