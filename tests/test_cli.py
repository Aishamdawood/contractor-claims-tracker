from ctracker.cli import main


def test_full_workflow(tmp_path, capsys):
    assert main(["generate", "--out", str(tmp_path)]) == 0
    assert (tmp_path / "progress.csv").exists()
    capsys.readouterr()

    assert main(["replay", "--data", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "PRODUCTIVITY_DRIFT" in out and "Contractor B" in out

    assert main(["replay", "--data", str(tmp_path), "--week", "10"]) == 0
    assert capsys.readouterr().out.strip() == "No alerts."

    assert main(["scorecard", "--data", str(tmp_path)]) == 0
    assert "Contractor scorecard" in capsys.readouterr().out

    assert main(["evidence", "--data", str(tmp_path), "--contractor", "Contractor C"]) == 0
    text = capsys.readouterr().out
    assert "Rebaselining evidence pack" in text and "not a legal" in text
