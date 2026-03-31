import sqlite3

conn = sqlite3.connect(r'c:\Users\demit\AppData\Local\ChipTimer\sessions\8795634f-15d6-4fdb-9c42-fa64f3501011\database.sqlite')
cursor = conn.cursor()

cursor.execute('SELECT name FROM sqlite_master WHERE type="table"')
tables = cursor.fetchall()
print('Tables in saved database:', [t[0] for t in tables])

for table in tables:
    if table[0] == 'participants':
        cursor.execute('SELECT COUNT(*) FROM participants')
        count = cursor.fetchone()[0]
        print(f'Participants table has {count} rows')
        if count > 0:
            cursor.execute('SELECT bib_nr, name FROM participants LIMIT 2')
            rows = cursor.fetchall()
            print('Sample data:', rows)
    elif table[0] == 'races':
        cursor.execute('SELECT COUNT(*) FROM races')
        race_count = cursor.fetchone()[0]
        print(f'Races table has {race_count} rows')

conn.close()
