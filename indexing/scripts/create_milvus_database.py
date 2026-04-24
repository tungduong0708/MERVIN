"""
Create Milvus database for AIC Challenge 2025
This script ensures the database exists before collections are created
"""

from pymilvus import connections, db
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def create_database():
    """Create the AIC Challenge 2025 database if it doesn't exist"""
    try:
        # Connect to Milvus
        connections.connect(
            alias="default",
            host="localhost",
            port="19530"
        )
        logger.info("✅ Connected to Milvus server")
        
        # List existing databases
        existing_dbs = db.list_database()
        logger.info(f"📋 Existing databases: {existing_dbs}")
        
        database_name = "aic_challenge_2025"
        
        # Create database if it doesn't exist
        if database_name not in existing_dbs:
            db.create_database(database_name)
            logger.info(f"✅ Created database: {database_name}")
        else:
            logger.info(f"ℹ️  Database already exists: {database_name}")
        
        # Verify database was created
        existing_dbs = db.list_database()
        if database_name in existing_dbs:
            logger.info(f"✅ Database '{database_name}' is ready")
            return True
        else:
            logger.error(f"❌ Failed to create database '{database_name}'")
            return False
            
    except Exception as e:
        logger.error(f"❌ Error: {e}")
        return False
    finally:
        connections.disconnect("default")
        logger.info("🔌 Disconnected from Milvus")

if __name__ == "__main__":
    print("\n" + "="*60)
    print("🗄️  Milvus Database Setup - AIC Challenge 2025")
    print("="*60 + "\n")
    
    success = create_database()
    
    if success:
        print("\n✅ Database setup complete!")
        print("\nNext steps:")
        print("1. Run the indexing scripts to create collections")
        print("2. Start the search service")
    else:
        print("\n❌ Database setup failed!")
        print("Make sure Milvus is running: docker-compose up -d")
