from sqlalchemy import text, inspect
from conftest import test_engine, test_table

def test_database_connection(test_engine):
    
    with test_engine.connect() as connection:
        result = result = connection.scalar(text("SELECT 1"))
        

        assert result == 1
        
def test_database_table(test_engine, test_table):
    
    ispector = inspect(test_engine)
    
    table_names = ispector.get_table_names()
    
    assert "short_links" in table_names
    assert "click_events" in table_names