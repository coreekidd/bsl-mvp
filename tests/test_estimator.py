from pathlib import Path

from mvp_estimator import MVPEstimator


def test_estimate_from_multiple_csvs(tmp_path: Path) -> None:
    box = tmp_path / "box.csv"
    adv = tmp_path / "advanced.csv"

    box.write_text(
        "player,season,team,pts,ast,trb,tov,wins,losses,games\n"
        "Player A,2024,AAA,31,8,9,3,58,24,79\n"
        "Player B,2024,BBB,28,10,6,4,45,37,78\n"
        "Player C,2024,CCC,26,7,12,2,61,21,80\n",
        encoding="utf-8",
    )

    adv.write_text(
        "player,season,team,bpm,vorp,ws,ts_pct\n"
        "Player A,2024,AAA,8.1,7.9,15.2,0.646\n"
        "Player B,2024,BBB,6.5,6.0,11.4,0.617\n"
        "Player C,2024,CCC,7.2,6.8,14.5,0.631\n",
        encoding="utf-8",
    )

    estimator = MVPEstimator()
    result = estimator.estimate_from_csvs([box, adv], top_n=3)

    assert len(result) == 3
    assert result[0].score >= result[1].score >= result[2].score
    assert "Player" in result[0].player_id
    assert 0 <= result[0].score <= 100
