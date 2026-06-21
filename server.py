#!/usr/bin/env python3
import json
import sqlite3
import os
import urllib.parse
from datetime import date, datetime
from http.server import HTTPServer, SimpleHTTPRequestHandler

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'botanic_garden.db')

CATEGORIES = ['乔木', '灌木', '草本', '藤本', '水生', '多肉']
TOUR_STATUSES = ['开放报名', '已满', '已结束']


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()
    c.executescript('''
        CREATE TABLE IF NOT EXISTS plants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            family TEXT NOT NULL,
            genus TEXT NOT NULL,
            category TEXT NOT NULL,
            bloom_month INTEGER NOT NULL,
            area TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS tours (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            tour_datetime TEXT NOT NULL,
            max_capacity INTEGER NOT NULL,
            guide TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT '开放报名',
            current_count INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS registrations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tour_id INTEGER NOT NULL,
            visitor_name TEXT NOT NULL,
            visitor_phone TEXT NOT NULL,
            registered_at TEXT NOT NULL,
            UNIQUE(tour_id, visitor_name, visitor_phone),
            FOREIGN KEY (tour_id) REFERENCES tours(id)
        );
    ''')
    conn.commit()
    conn.close()


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=os.path.dirname(os.path.abspath(__file__)), **kwargs)

    def _send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-cache')
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self):
        length = int(self.headers.get('Content-Length', 0))
        raw = self.rfile.read(length) if length > 0 else b''
        return json.loads(raw.decode('utf-8')) if raw else {}

    def log_message(self, format, *args):
        pass

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        if path == '/api/plants':
            self._get_plants(query)
        elif path == '/api/plants/stats':
            self._get_plants_stats(query)
        elif path == '/api/tours':
            self._get_tours(query)
        elif path == '/api/tours/today':
            self._get_tours_today()
        elif path == '/api/registrations':
            self._get_registrations(query)
        else:
            super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == '/api/plants':
            self._create_plant()
        elif path == '/api/tours':
            self._create_tour()
        elif path == '/api/registrations':
            self._create_registration()
        elif path == '/api/registrations/cancel':
            self._cancel_registration()
        elif path == '/api/tours/finish':
            self._finish_tour()
        else:
            self._send_json({'error': 'Not Found'}, 404)

    def _get_plants(self, query):
        conn = get_db()
        c = conn.cursor()
        sql = 'SELECT * FROM plants ORDER BY id DESC'
        params = []
        if 'category' in query:
            sql = 'SELECT * FROM plants WHERE category=? ORDER BY id DESC'
            params = [query['category'][0]]
        rows = c.execute(sql, params).fetchall()
        conn.close()
        self._send_json([dict(r) for r in rows])

    def _create_plant(self):
        body = self._read_body()
        required = ['name', 'family', 'genus', 'category', 'bloom_month', 'area']
        for k in required:
            if k not in body or not str(body[k]).strip():
                self._send_json({'error': f'缺少字段: {k}'}, 400)
                return
        if body['category'] not in CATEGORIES:
            self._send_json({'error': '类别无效'}, 400)
            return
        try:
            month = int(body['bloom_month'])
            if month < 1 or month > 12:
                raise ValueError()
        except (ValueError, TypeError):
            self._send_json({'error': '花期月份必须为1-12的整数'}, 400)
            return
        conn = get_db()
        c = conn.cursor()
        c.execute('''INSERT INTO plants (name, family, genus, category, bloom_month, area, created_at)
                     VALUES (?, ?, ?, ?, ?, ?, ?)''',
                  (body['name'].strip(), body['family'].strip(), body['genus'].strip(),
                   body['category'], month, body['area'].strip(),
                   datetime.now().isoformat()))
        conn.commit()
        new_id = c.lastrowid
        row = c.execute('SELECT * FROM plants WHERE id=?', (new_id,)).fetchone()
        conn.close()
        self._send_json(dict(row), 201)

    def _get_plants_stats(self, query):
        if 'year' not in query or 'month' not in query:
            self._send_json({'error': '缺少参数: year, month'}, 400)
            return
        try:
            year = int(query['year'][0])
            month = int(query['month'][0])
            if month < 1 or month > 12:
                raise ValueError()
        except (ValueError, TypeError):
            self._send_json({'error': 'year/month 参数无效'}, 400)
            return
        start = f'{year:04d}-{month:02d}-01 00:00:00'
        end_month = month + 1 if month < 12 else 1
        end_year = year if month < 12 else year + 1
        end = f'{end_year:04d}-{end_month:02d}-01 00:00:00'
        conn = get_db()
        c = conn.cursor()
        rows = c.execute('''SELECT category, COUNT(*) as cnt FROM plants
                            WHERE created_at >= ? AND created_at < ?
                            GROUP BY category''', (start, end)).fetchall()
        stats = {cat: 0 for cat in CATEGORIES}
        for r in rows:
            stats[r['category']] = r['cnt']
        conn.close()
        self._send_json({'year': year, 'month': month, 'stats': stats})

    def _get_tours(self, query):
        conn = get_db()
        c = conn.cursor()
        sql = 'SELECT * FROM tours ORDER BY tour_datetime ASC'
        rows = c.execute(sql).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            regs = c.execute('SELECT id, visitor_name, visitor_phone, registered_at FROM registrations WHERE tour_id=?',
                             (r['id'],)).fetchall()
            d['registrations'] = [dict(reg) for reg in regs]
            result.append(d)
        conn.close()
        self._send_json(result)

    def _get_tours_today(self):
        today = date.today().isoformat()
        conn = get_db()
        c = conn.cursor()
        rows = c.execute('''SELECT * FROM tours
                            WHERE substr(tour_datetime, 1, 10) = ?
                            ORDER BY tour_datetime ASC''', (today,)).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            regs = c.execute('SELECT id, visitor_name, visitor_phone, registered_at FROM registrations WHERE tour_id=?',
                             (r['id'],)).fetchall()
            d['registrations'] = [dict(reg) for reg in regs]
            result.append(d)
        conn.close()
        self._send_json({'today': today, 'tours': result})

    def _create_tour(self):
        body = self._read_body()
        required = ['name', 'tour_datetime', 'max_capacity', 'guide']
        for k in required:
            if k not in body or not str(body[k]).strip():
                self._send_json({'error': f'缺少字段: {k}'}, 400)
                return
        try:
            max_cap = int(body['max_capacity'])
            if max_cap <= 0:
                raise ValueError()
        except (ValueError, TypeError):
            self._send_json({'error': '最大人数必须为正整数'}, 400)
            return
        try:
            datetime.fromisoformat(body['tour_datetime'])
        except ValueError:
            self._send_json({'error': '日期时间格式错误，应为 YYYY-MM-DDTHH:MM'}, 400)
            return
        conn = get_db()
        c = conn.cursor()
        c.execute('''INSERT INTO tours (name, tour_datetime, max_capacity, guide, status, current_count)
                     VALUES (?, ?, ?, ?, '开放报名', 0)''',
                  (body['name'].strip(), body['tour_datetime'], max_cap, body['guide'].strip()))
        conn.commit()
        new_id = c.lastrowid
        row = c.execute('SELECT * FROM tours WHERE id=?', (new_id,)).fetchone()
        conn.close()
        self._send_json(dict(row), 201)

    def _finish_tour(self):
        body = self._read_body()
        if 'id' not in body:
            self._send_json({'error': '缺少字段: id'}, 400)
            return
        conn = get_db()
        c = conn.cursor()
        tour = c.execute('SELECT * FROM tours WHERE id=?', (body['id'],)).fetchone()
        if not tour:
            conn.close()
            self._send_json({'error': '导览不存在'}, 404)
            return
        c.execute('UPDATE tours SET status=? WHERE id=?', ('已结束', body['id']))
        conn.commit()
        row = c.execute('SELECT * FROM tours WHERE id=?', (body['id'],)).fetchone()
        conn.close()
        self._send_json(dict(row))

    def _get_registrations(self, query):
        conn = get_db()
        c = conn.cursor()
        sql = '''SELECT r.*, t.name as tour_name, t.tour_datetime
                 FROM registrations r JOIN tours t ON r.tour_id = t.id
                 ORDER BY r.id DESC'''
        rows = c.execute(sql).fetchall()
        conn.close()
        self._send_json([dict(r) for r in rows])

    def _create_registration(self):
        body = self._read_body()
        required = ['tour_id', 'visitor_name', 'visitor_phone']
        for k in required:
            if k not in body or not str(body[k]).strip():
                self._send_json({'error': f'缺少字段: {k}'}, 400)
                return
        conn = get_db()
        c = conn.cursor()
        try:
            c.execute('BEGIN IMMEDIATE')
            tour = c.execute('SELECT * FROM tours WHERE id=?', (body['tour_id'],)).fetchone()
            if not tour:
                conn.rollback()
                conn.close()
                self._send_json({'error': '导览不存在'}, 404)
                return
            if tour['status'] == '已结束':
                conn.rollback()
                conn.close()
                self._send_json({'error': '导览已结束，无法报名'}, 400)
                return
            if tour['status'] != '开放报名':
                conn.rollback()
                conn.close()
                self._send_json({'error': '导览当前不接受报名'}, 400)
                return
            existing = c.execute('''SELECT id FROM registrations
                                     WHERE tour_id=? AND visitor_name=? AND visitor_phone=?''',
                                   (body['tour_id'], body['visitor_name'].strip(),
                                    body['visitor_phone'].strip())).fetchone()
            if existing:
                conn.rollback()
                conn.close()
                self._send_json({'error': '您已报名该导览，请勿重复报名'}, 400)
                return
            if tour['current_count'] >= tour['max_capacity']:
                c.execute('UPDATE tours SET status=? WHERE id=?', ('已满', tour['id']))
                conn.rollback()
                conn.close()
                self._send_json({'error': '报名人数已满'}, 400)
                return
            new_count = tour['current_count'] + 1
            new_status = '已满' if new_count >= tour['max_capacity'] else '开放报名'
            c.execute('''INSERT INTO registrations (tour_id, visitor_name, visitor_phone, registered_at)
                         VALUES (?, ?, ?, ?)''',
                      (body['tour_id'], body['visitor_name'].strip(),
                       body['visitor_phone'].strip(), datetime.now().isoformat()))
            c.execute('UPDATE tours SET current_count=?, status=? WHERE id=?',
                      (new_count, new_status, tour['id']))
            conn.commit()
            reg = c.execute('SELECT * FROM registrations WHERE id=?', (c.lastrowid,)).fetchone()
            updated_tour = c.execute('SELECT * FROM tours WHERE id=?', (tour['id'],)).fetchone()
            conn.close()
            self._send_json({'registration': dict(reg), 'tour': dict(updated_tour)}, 201)
        except sqlite3.Error as e:
            conn.rollback()
            conn.close()
            self._send_json({'error': f'数据库错误: {str(e)}'}, 500)

    def _cancel_registration(self):
        body = self._read_body()
        if 'id' not in body:
            self._send_json({'error': '缺少字段: id'}, 400)
            return
        conn = get_db()
        c = conn.cursor()
        try:
            c.execute('BEGIN IMMEDIATE')
            reg = c.execute('SELECT * FROM registrations WHERE id=?', (body['id'],)).fetchone()
            if not reg:
                conn.rollback()
                conn.close()
                self._send_json({'error': '报名记录不存在'}, 404)
                return
            tour = c.execute('SELECT * FROM tours WHERE id=?', (reg['tour_id'],)).fetchone()
            if not tour:
                conn.rollback()
                conn.close()
                self._send_json({'error': '关联导览不存在'}, 404)
                return
            c.execute('DELETE FROM registrations WHERE id=?', (body['id'],))
            new_count = max(tour['current_count'] - 1, 0)
            new_status = tour['status']
            if new_count < tour['max_capacity'] and tour['status'] == '已满':
                new_status = '开放报名'
            if tour['status'] != '已结束':
                c.execute('UPDATE tours SET current_count=?, status=? WHERE id=?',
                          (new_count, new_status, tour['id']))
            conn.commit()
            updated_tour = c.execute('SELECT * FROM tours WHERE id=?', (tour['id'],)).fetchone()
            conn.close()
            self._send_json({'tour': dict(updated_tour)})
        except sqlite3.Error as e:
            conn.rollback()
            conn.close()
            self._send_json({'error': f'数据库错误: {str(e)}'}, 500)


def main():
    init_db()
    server = HTTPServer(('localhost', 5847), Handler)
    print('植物园导览预约管理系统已启动')
    print('访问地址: http://localhost:5847')
    print('按 Ctrl+C 停止服务器')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n服务器已停止')
        server.server_close()


if __name__ == '__main__':
    main()
