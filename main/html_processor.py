from queries.base_queries import BaseQueries

class HTML_Processor:
    def __init__(self, history_list, db, user_id):
        BaseQueries(db, user_id).insert_history(history_list)
