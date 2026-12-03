def test_authorized_snapshot_default_and_explicit_date(client, owner_headers):
    saved = client.put('/api/company/analysis-settings', headers=owner_headers, json={
        'data_preferences': {'include_erp': True, 'allow_generated_data': True}})
    assert saved.status_code == 200
    r = client.get('/api/management-analysis/summary?include_external=false', headers=owner_headers)
    assert r.status_code == 200
    data = r.json()
    assert data['as_of'] == data['erp_snapshot_as_of']
    assert data['cash_flow']['base']['value']['daily'][0]['balance'] == 3200000000
    assert data['order_backlog']['value']['KRW'] == 4293980000
    assert data['sales']['value']['due_next_30_days']['KRW'] == 1847000000
    assert all(abs(p['attainment_percent'] - 91.75) < 0.02 for p in data['production']['value']['products'])
    assert data['inventory']['value']
    assert data['cash_flow']['base']['value']['minimum_balance'] == -2482000000
    r = client.get('/api/management-analysis/summary?include_external=false&as_of=2026-12-03', headers=owner_headers)
    assert r.status_code == 200
    assert r.json()['as_of'] == '2026-12-03'
    assert r.json()['erp_snapshot_as_of'] == data['erp_snapshot_as_of']
    assert r.json()['cash_flow']['base']['value'] is None
    client.put('/api/company/analysis-settings', headers=owner_headers, json={
        'data_preferences': {'include_erp': False, 'allow_generated_data': True}})
