import requests
from bs4 import BeautifulSoup
import pandas as pd
import re
import json
import numpy as np
import uuid
from datetime import date, timedelta
import os
import psycopg2
from psycopg2.extras import execute_values


url = "https://www.imdb.com/chart/top/"
headers = {"User-Agent": "Mozilla/5.0"}

r = requests.get(url, headers=headers)
data = json.loads(
    r.text.split('<script id="__NEXT_DATA__" type="application/json">')[1]
          .split('</script>')[0]
)

edges = data["props"]["pageProps"]["pageData"]["chartTitles"]["edges"]

movies = []
for e in edges:
    node = e["node"]
    movies.append({
        "title": node["titleText"]["text"],
        "year": node["releaseYear"]["year"],
        "rating": node["ratingsSummary"]["aggregateRating"],
        "current_rank": e["currentRank"],
        "plot": node["plot"]["plotText"]["plainText"],
        "url": f"https://www.imdb.com/title/{e['node']['id']}/"
    })

df = pd.DataFrame(movies)


def get_cast_and_directors(url):
    r = requests.get(url, headers=headers)
    soup = BeautifulSoup(r.text, "html.parser")

    # Directors
    directors = [
        a.text.strip()
        for a in soup.select('li[data-testid="title-pc-principal-credit"] a')
    ]

    # Stars
    stars = [
        a.text.strip()
        for a in soup.select('a[data-testid="title-cast-item__actor"]')
    ]

    return ", ".join(directors), ", ".join(stars)

df[["directors", "actors"]] = df["url"].apply(lambda u: pd.Series(get_cast_and_directors(u)))


def split_to_columns(df, col, delimiter=",\s*"):
    split_df = df[col].str.split(delimiter, expand=True)
    split_df.columns = [f"{col}_{i+1}" for i in range(split_df.shape[1])]
    return split_df

for col in ["actors", "directors"]:
    df = pd.concat([df.drop(columns=[col]), split_to_columns(df, col)], axis=1)

df = df.dropna(subset=['title'])


df['movie_id'] = df['url'].str.extract(r'(tt\d+)')


movies = df[['movie_id', 'title', 'year', 'rating', 'current_rank', 'plot', 'url']]
movies['update_date'] = date.today() - timedelta(days=date.today().weekday()) - timedelta(days=7)


def create_unique_entity_table(df_bridge, entity_name_col):
    
    target_cols = [c for c in df_bridge.columns if c.startswith(entity_name_col)]
    unique_entities = pd.unique(df_bridge[target_cols].values.ravel())
    unique_entities = [a for a in unique_entities if pd.notna(a) and a != '']
    
    return unique_entities

actors = pd.DataFrame(create_unique_entity_table(df, 'actors_'), columns = ['actors_name'])
directors = pd.DataFrame(create_unique_entity_table(df, 'directors_'), columns = ['directors_name'])


DB_HOST = "65.109.141.219"
DB_PORT = 5432
DB_NAME = "top250_imdbmovies"
DB_USER = "github_project_2_db"
DB_PASSWORD = "github_project_2_db"

# --- Connect to Postgres ---
conn = psycopg2.connect(
    host=DB_HOST,
    port=DB_PORT,
    dbname=DB_NAME,
    user=DB_USER,
    password=DB_PASSWORD
)

cur = conn.cursor()

actors_hist = pd.read_sql_query("SELECT * FROM actors;", conn)
directors_hist = pd.read_sql_query("SELECT * FROM directors;", conn)
movie_actor_hist = pd.read_sql_query("SELECT * FROM movie_actor;", conn)
movie_director_hist = pd.read_sql_query("SELECT * FROM movie_director;", conn)


actors_hist_unq = actors_hist[['actors_name', 'actors_id']].drop_duplicates()
actors = actors.merge(actors_hist_unq, on='actors_name', how='left')
actors['actors_id'] = actors['actors_id'].combine_first(pd.Series([uuid.uuid4() for _ in range(actors['actors_id'].isna().sum())]))

directors_hist_unq = directors_hist[['directors_name', 'directors_id']].drop_duplicates()
directors = directors.merge(directors_hist_unq, on='directors_name', how='left')
directors['directors_id'] = directors['directors_id'].combine_first(pd.Series([uuid.uuid4() for _ in range(directors['directors_id'].isna().sum())]))


def create_movie_entity_bridge(df, entity_prefix, movie_id_col='movie_id'):

    entity_cols = [c for c in df.columns if c.startswith(entity_prefix)]
    
    bridge = pd.melt(
        df,
        id_vars=[movie_id_col],
        value_vars=entity_cols,
        value_name=f'{entity_prefix[:-1]}_name' 
    ).drop(columns=['variable'])
    
    bridge = bridge.dropna(subset=[f'{entity_prefix[:-1]}_name'])
    bridge = bridge[bridge[f'{entity_prefix[:-1]}_name'] != '']
    
    return bridge


movie_actor = create_movie_entity_bridge(df, 'actors_')
movie_actor = movie_actor.merge(actors, on =['actors_name'], how='inner')
movie_actor = movie_actor[['movie_id', 'actors_id']]

movie_director = create_movie_entity_bridge(df, 'directors_')
movie_director = movie_director.merge(directors, on =['directors_name'], how='inner')
movie_director = movie_director[['movie_id', 'directors_id']]


movies['movie_id'] = movies['movie_id'].astype(str)
movies['title'] = movies['title'].astype(str)
movies['year'] = movies['year'].apply(lambda x: int(x) if pd.notna(x) else None)
movies['rating'] = movies['rating'].apply(lambda x: float(x) if pd.notna(x) else None)
movies['current_rank'] = movies['current_rank'].apply(lambda x: int(x) if pd.notna(x) else None)
movies['plot'] = movies['plot'].astype(str)
movies['url'] = movies['url'].astype(str)
movies['update_date'] = pd.to_datetime(movies['update_date']).dt.date  # converts to Python datetime.date

movies = movies[['movie_id', 'title', 'year', 'rating', 'current_rank', 'plot', 'url', 'update_date']]


actors_new = actors.loc[~actors['actors_id'].isin(actors_hist['actors_id'])]
directors_new = directors.loc[~directors['directors_id'].isin(directors_hist['directors_id'])]
movie_actor_new = movie_actor.loc[(~movie_actor['actors_id'].isin(movie_actor_hist['actors_id'])) & (~movie_actor['movie_id'].isin(movie_actor_hist['movie_id']))]
movie_director_new = movie_director.loc[(~movie_director['directors_id'].isin(movie_director_hist['directors_id'])) & (~movie_director['movie_id'].isin(movie_director_hist['movie_id']))]


movies['movie_id'] = movies['movie_id'].astype(str)
actors['actors_id'] = actors['actors_id'].astype(str)
directors['directors_id'] = directors['directors_id'].astype(str)
movie_actor['actors_id'] = movie_actor['actors_id'].astype(str)
movie_director['directors_id'] = movie_director['directors_id'].astype(str)


movies_tuples = list(movies[['movie_id', 'title', 'year', 'rating', 'current_rank', 'plot', 'url', 'update_date']].itertuples(index=False, name=None))

sql_movies = """
INSERT INTO movies (movie_id, title, year, rating, current_rank, plot, url, update_date)
VALUES %s
ON CONFLICT (movie_id, update_date) DO NOTHING;
"""

execute_values(cur, sql_movies, movies_tuples)
conn.commit()

# ----------------------------
# Actors table - unique by actors_id
# ----------------------------
actors_tuples = list(actors[['actors_id', 'actors_name']].itertuples(index=False, name=None))

sql_actors = """
INSERT INTO actors (actors_id, actors_name)
VALUES %s
ON CONFLICT (actors_id) DO UPDATE
SET actors_name = EXCLUDED.actors_name;
"""

execute_values(cur, sql_actors, actors_tuples)
conn.commit()

# ----------------------------
# Directors table - unique by directors_id
# ----------------------------
directors_tuples = list(directors[['directors_id', 'directors_name']].itertuples(index=False, name=None))

sql_directors = """
INSERT INTO directors (directors_id, directors_name)
VALUES %s
ON CONFLICT (directors_id) DO UPDATE
SET directors_name = EXCLUDED.directors_name;
"""

execute_values(cur, sql_directors, directors_tuples)
conn.commit()

# ----------------------------
# Movie-Actor bridge table - unique pair (movie_id, actors_id)
# ----------------------------
movie_actor_tuples = list(movie_actor[['movie_id', 'actors_id']].itertuples(index=False, name=None))

sql_movie_actor = """
INSERT INTO movie_actor (movie_id, actors_id)
VALUES %s
ON CONFLICT (movie_id, actors_id) DO NOTHING;
"""

execute_values(cur, sql_movie_actor, movie_actor_tuples)
conn.commit()

# ----------------------------
# Movie-Director bridge table - unique pair (movie_id, directors_id)
# ----------------------------
movie_director_tuples = list(movie_director[['movie_id', 'directors_id']].itertuples(index=False, name=None))

sql_movie_director = """
INSERT INTO movie_director (movie_id, directors_id)
VALUES %s
ON CONFLICT (movie_id, directors_id) DO NOTHING;
"""

execute_values(cur, sql_movie_director, movie_director_tuples)
conn.commit()