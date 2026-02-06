import mysql.connector

dataBase = mysql.connector.connect(
    host='localhost',
    user='adoh',
    passwd='#Password1234',
)

# prepare a cursor object
cursorObject = dataBase.cursor()

# create a database
cursorObject.execute(
    'CREATE DATABASE myproject_db'
)
print("ALL DONE!!")
# dataBase.commit()
