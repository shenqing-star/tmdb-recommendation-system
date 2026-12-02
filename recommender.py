import pandas as pd
import pymysql
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import MinMaxScaler
import logging
import os

logger = logging.getLogger(__name__)


class MovieRecommender:
    def __init__(self):
        self.df = self.load_data()
        self.similarity_matrix = self.prepare_similarity_matrix()

    def load_data(self):
        """从数据库加载电影数据"""
        try:
            connection = pymysql.connect(
                host=os.environ.get('DB_HOST', 'localhost'),
                user=os.environ.get('DB_USER', 'root'),
                password=os.environ.get('DB_PASSWORD', ''),
                database=os.environ.get('DB_NAME', 'tmdb_movies'),
                port=int(os.environ.get('DB_PORT', '3306')),
                charset='utf8mb4',
                cursorclass=pymysql.cursors.DictCursor
            )

            with connection.cursor() as cursor:
                query = """
                SELECT 
                    m.id, m.title, m.original_title, m.overview, 
                    m.release_date, m.popularity, m.vote_average, 
                    m.vote_count, m.adult, m.video, m.poster_path, 
                    m.backdrop_path, m.original_language, m.budget, 
                    m.revenue, m.runtime, m.status, m.tagline,
                    GROUP_CONCAT(DISTINCT g.name ORDER BY g.name SEPARATOR ', ') AS genres,
                    GROUP_CONCAT(DISTINCT pc.name ORDER BY pc.name SEPARATOR ', ') AS production_companies
                FROM movies m
                LEFT JOIN movie_genres mg ON m.id = mg.movie_id
                LEFT JOIN genres g ON mg.genre_id = g.id
                LEFT JOIN movie_companies mc ON m.id = mc.movie_id
                LEFT JOIN production_companies pc ON mc.company_id = pc.id
                GROUP BY m.id
                """
                cursor.execute(query)
                movies = cursor.fetchall()

                df = pd.DataFrame(movies)

                # 数据预处理
                df['release_date'] = pd.to_datetime(df['release_date'])
                df['release_year'] = df['release_date'].dt.year

                # 创建片长区间
                bins = [0, 60, 90, 120, 180, np.inf]
                labels = ['<1小时', '1-1.5小时', '1.5-2小时', '2-3小时', '>3小时']
                df['duration_range'] = pd.cut(df['runtime'], bins=bins, labels=labels)

                # 处理NaN值
                text_columns = ['genres', 'production_companies', 'overview']
                for col in text_columns:
                    df[col] = df[col].fillna('未知')

                return df

        except Exception as e:
            logger.error(f"数据加载失败: {e}")
            return pd.DataFrame()
        finally:
            if 'connection' in locals():
                connection.close()

    def prepare_similarity_matrix(self):
        """准备内容相似性矩阵"""
        if self.df.empty:
            return np.array([])

        try:
            self.df['content_features'] = (
                    self.df['genres'].astype(str) + ' ' +
                    self.df['original_language'].astype(str) + ' ' +
                    self.df['duration_range'].astype(str) + ' ' +
                    self.df['production_companies'].astype(str)
            )

            tfidf = TfidfVectorizer(stop_words='english')
            tfidf_matrix = tfidf.fit_transform(self.df['content_features'])
            return cosine_similarity(tfidf_matrix, tfidf_matrix)
        except Exception as e:
            logger.error(f"相似度矩阵创建失败: {e}")
            return np.array([])

    def get_filter_options(self):
        """获取筛选选项"""
        if self.df.empty:
            return {
                'years': [],
                'languages': [],
                'genres': [],
                'companies': []
            }

        options = {
            'years': sorted(self.df['release_year'].unique().tolist()),
            'languages': sorted(self.df['original_language'].unique().tolist()),
            'genres': sorted(set(g for genres in self.df['genres'].str.split(',').dropna()
                                 for g in genres if g.strip())),
            'companies': sorted(set(c for companies in self.df['production_companies'].str.split(',').dropna()
                                    for c in companies if c.strip()))
        }
        return options

    def recommend_movies(self, filters, top_n=50):
        """推荐电影主逻辑"""
        if self.df.empty:
            return pd.DataFrame()

        # 应用筛选条件
        filtered = self.df.copy()

        if filters.get('year'):
            filtered = filtered[filtered['release_year'] == int(filters['year'])]

        if filters.get('language'):
            filtered = filtered[filtered['original_language'] == filters['language']]

        if filters.get('duration'):
            filtered = filtered[filtered['duration_range'] == filters['duration']]

        if filters.get('genres'):
            selected_genres = [g.strip() for g in filters['genres'].split(',')]
            mask = filtered['genres'].apply(
                lambda x: any(genre in str(x) for genre in selected_genres))
            filtered = filtered[mask]

        if filters.get('company'):
            filtered = filtered[filtered['production_companies'].str.contains(
                filters['company'], na=False)]

        if filters.get('min_rating'):
            filtered = filtered[filtered['vote_average'] >= float(filters['min_rating'])]

        if not filtered.empty:
            # 有匹配结果，按人气排序
            result = filtered.sort_values('popularity', ascending=False).head(top_n)
            result['recommendation_type'] = '精准匹配'
            return result
        else:
            # 无匹配结果，使用内容相似性推荐
            return self.content_based_recommendation(filters, top_n)

    def content_based_recommendation(self, filters, top_n=10):
        """基于内容相似性推荐"""
        if self.similarity_matrix.size == 0:
            return pd.DataFrame()

        # 创建虚拟电影代表用户偏好
        virtual_movie = {
            'genres': filters.get('genres', '未知'),
            'original_language': filters.get('language', 'en'),
            'duration_range': filters.get('duration', '1.5-2小时'),
            'production_companies': filters.get('company', '未知')
        }

        # 将虚拟电影添加到DataFrame末尾
        temp_df = self.df.copy()
        temp_df.loc[len(temp_df)] = {**virtual_movie, 'title': '虚拟电影'}

        # 重新计算相似度
        temp_df['content_features'] = (
                temp_df['genres'].astype(str) + ' ' +
                temp_df['original_language'].astype(str) + ' ' +
                temp_df['duration_range'].astype(str) + ' ' +
                temp_df['production_companies'].astype(str)
        )

        tfidf = TfidfVectorizer(stop_words='english')
        tfidf_matrix = tfidf.fit_transform(temp_df['content_features'])
        sim_matrix = cosine_similarity(tfidf_matrix, tfidf_matrix)

        # 获取推荐电影
        sim_scores = list(enumerate(sim_matrix[-1]))
        sim_scores = sorted(sim_scores, key=lambda x: x[1], reverse=True)
        movie_indices = [i[0] for i in sim_scores[1:top_n + 1]]

        recommendations = self.df.iloc[movie_indices].copy()
        recommendations['similarity'] = [i[1] for i in sim_scores[1:top_n + 1]]
        recommendations['recommendation_type'] = '相似推荐'

        # 标准化评分
        scaler = MinMaxScaler()
        recommendations['similarity_norm'] = scaler.fit_transform(
            recommendations['similarity'].values.reshape(-1, 1)).flatten()
        recommendations['popularity_norm'] = scaler.fit_transform(
            recommendations['popularity'].values.reshape(-1, 1)).flatten()

        # 计算综合得分
        recommendations['composite_score'] = (
                0.6 * recommendations['similarity_norm'] +
                0.4 * recommendations['popularity_norm']
        )

        return recommendations.sort_values('composite_score', ascending=False)