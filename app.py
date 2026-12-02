from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from recommender import MovieRecommender
from werkzeug.security import generate_password_hash, check_password_hash
import logging
import os
import secrets

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY') or secrets.token_hex(32)

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 用户数据库
users = {}
if os.environ.get('APP_USERNAME') and os.environ.get('APP_PASSWORD'):
    users[os.environ['APP_USERNAME']] = generate_password_hash(os.environ['APP_PASSWORD'])

# 初始化推荐系统
recommender = MovieRecommender()


@app.route('/')
def home():
    if 'username' not in session:
        return redirect(url_for('login'))
    return render_template('index.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        if username in users and check_password_hash(users[username], password):
            session['username'] = username
            return redirect(url_for('home'))
        else:
            return render_template('login.html', error='用户名或密码错误')
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.pop('username', None)
    return redirect(url_for('login'))


@app.route('/recommend', methods=['POST'])
def get_recommendations():
    if 'username' not in session:
        return redirect(url_for('login'))

    filters = {
        'year': request.form.get('year'),
        'language': request.form.get('language'),
        'duration': request.form.get('duration'),
        'genres': request.form.get('genres'),
        'company': request.form.get('company'),
        'min_rating': request.form.get('min_rating')
    }

    recommendations = recommender.recommend_movies(filters)
    results = recommendations.to_dict('records')
    return render_template('results.html', results=results)


@app.route('/filter_options')
def get_filter_options():
    options = recommender.get_filter_options()
    return jsonify(options)


if __name__ == '__main__':
    app.run(debug=True)