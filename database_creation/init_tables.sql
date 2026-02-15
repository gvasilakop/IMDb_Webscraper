CREATE TABLE IF NOT EXISTS movies (
    movie_id      VARCHAR(255) NOT NULL,
    title         VARCHAR(255) NOT NULL,
    year  		  INT,
	rating 		  NUMERIC(2,1),
	current_rank  INT,
    plot          TEXT,
    url           VARCHAR(500),
    update_date    DATE,
	PRIMARY KEY (movie_id, update_date)
);


CREATE TABLE IF NOT EXISTS actors (
    actors_id     VARCHAR(255) PRIMARY KEY,
    actors_name   VARCHAR(255) NOT NULL
);


CREATE TABLE IF NOT EXISTS directors (
    directors_id  VARCHAR(255) PRIMARY KEY,
    directors_name VARCHAR(255) NOT NULL
);


CREATE TABLE IF NOT EXISTS movie_actor (
    movie_id   VARCHAR(255) NOT NULL,
    actors_id  VARCHAR(255) NOT NULL,
    PRIMARY KEY (movie_id, actors_id),
    FOREIGN KEY (actors_id) REFERENCES actors(actors_id)
);


CREATE TABLE IF NOT EXISTS movie_director (
    movie_id     VARCHAR(255) NOT NULL,
    directors_id VARCHAR(255) NOT NULL,
    PRIMARY KEY (movie_id, directors_id),
    FOREIGN KEY (directors_id) REFERENCES directors(directors_id)
);