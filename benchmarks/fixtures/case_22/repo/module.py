import csv

def fields(text):
    return next(csv.reader([text]))
