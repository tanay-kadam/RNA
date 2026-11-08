"""Leaderboard coverage must retain repeated rows and distinguish source links."""
from scripts.inventory_leaderboard_variants import parse_entries, repository_url


def test_rows_preserve_duplicate_variants_and_normalize_markdown() -> None:
    table = '<h3>Leaderboard for ogbl-ppa</h3><table><tr><th>Rank</th><th>Method</th><th>Ext.</th><th>Test</th><th>Val</th><th>References</th></tr>'
    table += ''.join(f'<tr><td>{rank}</td><td>**Neural Common Neighbor **</td><td>No</td><td>{score}</td><td>0.6</td><td><a href="https://github.com/a/b">Code</a></td></tr>' for rank, score in [(1, .7), (2, .6)])
    entries = parse_entries(table + '</table>')
    assert len(entries) == 2
    assert entries[0]['method'] == 'Neural Common Neighbor'
    assert entries[0]['entry_id'] != entries[1]['entry_id']
    assert entries[0]['columns']['Test'] == '0.7'
    assert entries[0]['status'] == 'pending'
    astar = parse_entries(table.replace('**Neural Common Neighbor **', 'A*Net') + '</table>')
    assert astar[0]['method'] == 'A*Net'


def test_repository_boundaries_and_non_github_references() -> None:
    assert repository_url('https://github.com/a/b/tree/main/src') == ('https://github.com/a/b.git', 'a__b')
    assert repository_url('https://github.com/a/b.git') == ('https://github.com/a/b.git', 'a__b')
    assert repository_url('mailto:someone@example.com') is None
