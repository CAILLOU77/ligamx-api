-- Oráculo independiente: no lee standings ni llama a la reconstrucción Python.
-- Solo fase regular y partidos terminados con ambos marcadores conocidos.
WITH finalizados AS (
    SELECT home_team_id, away_team_id, home_score, away_score
    FROM matches
    WHERE season_id = :season_id AND status = 'finished'
      AND stage_name = 'regular'
      AND home_score IS NOT NULL AND away_score IS NOT NULL
), lados AS (
    SELECT home_team_id AS team_id, home_score AS gf, away_score AS gc
    FROM finalizados
    UNION ALL
    SELECT away_team_id AS team_id, away_score AS gf, home_score AS gc
    FROM finalizados
)
SELECT team_id, COUNT(*) AS played,
       SUM(CASE WHEN gf > gc THEN 1 ELSE 0 END) AS won,
       SUM(CASE WHEN gf = gc THEN 1 ELSE 0 END) AS drawn,
       SUM(CASE WHEN gf < gc THEN 1 ELSE 0 END) AS lost,
       SUM(gf) AS goals_for, SUM(gc) AS goals_against,
       SUM(CASE WHEN gf > gc THEN 3 WHEN gf = gc THEN 1 ELSE 0 END) AS points
FROM lados
GROUP BY team_id;
