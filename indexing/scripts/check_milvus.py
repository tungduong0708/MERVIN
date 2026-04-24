"""
Check Milvus database and collections
"""

from pymilvus import connections, db, utility, Collection
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def check_milvus():
    """Check Milvus databases and collections"""
    try:
        # Connect to Milvus
        connections.connect(
            alias="default",
            host="localhost",
            port="19530"
        )
        logger.info("✅ Connected to Milvus server")
        
        # List all databases
        existing_dbs = db.list_database()
        print(f"\n📋 Available databases: {existing_dbs}")
        
        # Also check for aic_challenge_2025 specifically
        target_db = "aic_challenge_2025"
        if target_db in existing_dbs:
            print(f"\n✅ Target database '{target_db}' exists!")
        else:
            print(f"\n⚠️  Target database '{target_db}' NOT found")
            print("   Creating it now...")
            try:
                db.create_database(target_db)
                print(f"   ✅ Created database: {target_db}")
                existing_dbs = db.list_database()
            except Exception as e:
                print(f"   ❌ Failed to create: {e}")
        
        # Check each database
        for database_name in existing_dbs:
            print(f"\n🗄️  Database: {database_name}")
            db.using_database(database_name)
            
            # List collections in this database
            collections = utility.list_collections()
            if collections:
                print(f"   Collections found: {len(collections)}")
                
                # Get details of each collection
                for coll_name in collections:
                    try:
                        coll = Collection(coll_name)
                        print(f"   - {coll_name}: {coll.num_entities:,} entities")
                    except Exception as e:
                        print(f"   - {coll_name}: Error - {e}")
            else:
                print(f"   No collections found")
        
        return True
            
    except Exception as e:
        logger.error(f"❌ Error: {e}")
        return False
    finally:
        connections.disconnect("default")

if __name__ == "__main__":
    print("\n" + "="*60)
    print("🔍 Milvus Database Inspector")
    print("="*60)
    
    check_milvus()
