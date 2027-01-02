"""Opaque local sessions, synchronizer tokens and per-account/address throttling."""
import hashlib
import re
import secrets
import time
from flask import abort, request, g, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from .database import one, rows, audit, now

ROLES=('Administrator','Electricity Officer','Viewer')
FIELDS='id,username,email,role,is_active,created_at,last_login'

def password(value):
    if not isinstance(value,str) or len(value)<12 or len(value)>256 or not value.strip():
        raise ValueError("Choose a password of 12 to 256 characters.")
    return generate_password_hash(value,method='scrypt:32768:8:1')

def add_user(db,data,role):
    name=data.get('username','').strip()
    email=data.get('email','').strip().lower()
    if not re.fullmatch(r"[\w .-]{2,48}",name) or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",email) or len(email)>180 or role not in ROLES:
        raise ValueError("Use a 2–48 character username, valid email and listed role.")
    return db.execute("INSERT INTO users(username,email,password_hash,role,created_at) VALUES(?,?,?,?,?)",
                      (name,email,password(data.get('password')),role,now())).lastrowid

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

def identify(db):
    g.token=digest(request.cookies.get('grid_session',''))
    g.user=one(db,"SELECT "+FIELDS+",csrf FROM users JOIN sessions ON users.id=sessions.user_id WHERE token=? AND expires>? AND is_active=1",(g.token,int(time.time())))
    g.uid=g.user['id'] if g.user else None

def require(*roles):
    if not g.user:
        abort(401,"Sign in to continue.")
    if roles and g.user['role'] not in roles:
        abort(403,"Your role cannot perform this action.")

def editor():
    require(*ROLES[:2])

def admin():
    require(ROLES[0])

def csrf_check():
    require()
    token=request.headers.get('X-CSRF-Token','')
    if not secrets.compare_digest(g.user['csrf'].encode(),token.encode()):
        abort(403,"Refresh this page to renew the request token.")

def me():
    user=dict(g.user or {})
    return dict(csrf=user.pop('csrf',''),user=user or None,setup=not one(g.db,'SELECT id FROM users LIMIT 1'))

def authenticate(data,code=None):
    db=g.db
    t=int(time.time())
    db.execute("DELETE FROM sessions WHERE expires<=?",(t,))
    db.execute("DELETE FROM attempts WHERE at<?",(t-900,))
    ident=data.get('username','').strip()[:180]
    key='setup' if code is not None else digest(ident.lower())
    addr='ip:'+str(request.remote_addr)
    for k,n in [(addr,30),(key,6)]:
        if one(db,"SELECT count(*) n FROM attempts WHERE key=?",(k,))['n']>=n:
            abort(429,"Too many attempts. Try again in 15 minutes.")
    def deny():
        db.executemany("INSERT INTO attempts VALUES (?,?)",[(key,t),(addr,t)])
        audit(db,None,'Sign-in failed')
        return jsonify(error='Check your setup code.' if code is not None else 'Check your username and password.'),401
    if code is not None:
        if one(db,"SELECT id FROM users LIMIT 1"):
            abort(409,"Workspace already configured.")
        if not code or not secrets.compare_digest(code.encode(),str(data.get('code','')).strip().encode()):
            return deny()
        uid=add_user(db,data,ROLES[0])
        audit(db,uid,'Administrator setup')
    else:
        u=one(db,"SELECT * FROM users WHERE (username=? OR email=?) AND is_active=1",(ident,ident))
        pw=data.get('password','')
        if not isinstance(pw,str) or len(pw)>256 or not u or not check_password_hash(u['password_hash'],pw):
            return deny()
        uid=u['id']
    db.execute("DELETE FROM attempts WHERE key=?",(key,))
    db.execute('UPDATE users SET last_login=? WHERE id=?',(now(),uid))
    token=secrets.token_urlsafe(32)
    ttl=604800 if data.get('remember') else 28800
    db.execute('DELETE FROM sessions WHERE token=?',(g.token,))
    db.execute('INSERT INTO sessions VALUES(?,?,?,?)',(digest(token),uid,secrets.token_urlsafe(32),t+ttl))
    audit(db,uid,'Signed in')
    g.user=one(db,"SELECT "+FIELDS+",csrf FROM users JOIN sessions ON users.id=user_id WHERE token=?",(digest(token),))
    resp=jsonify(me())
    resp.set_cookie('grid_session',token,max_age=ttl if data.get('remember') else None,httponly=True,secure=request.is_secure,samesite='Strict')
    return resp

def accounts(data):
    admin()
    db=g.db
    if request.method=='GET':
        return {"users":rows(db,"SELECT "+FIELDS+" FROM users ORDER BY username")}
    if data.get('id'):
        uid=int(data['id'])
        u=one(db,"SELECT * FROM users WHERE id=?",(uid,))
        if not u:
            abort(404,"User not found.")
        role=data.get('role',u['role'])
        active=int(data.get('is_active',u['is_active']))
        if role not in ROLES or active not in (0,1) or (uid==g.uid and (role!=ROLES[0] or not active)):
            raise ValueError("An administrator cannot disable or demote their own account.")
        pw=password(data['password']) if data.get('password') else u['password_hash']
        db.execute("UPDATE users SET role=?,is_active=?,password_hash=? WHERE id=?",(role,active,pw,uid))
        db.execute("DELETE FROM sessions WHERE user_id=?",(uid,))
        audit(db,g.uid,'User updated','user',uid)
    else:
        uid=add_user(db,data,data.get('role'))
        audit(db,g.uid,'User created','user',uid)
    return {'id':uid}
