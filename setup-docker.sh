#!/bin/bash

echo "🚀 Setting up MedGPT with Docker on Ubuntu..."

# Create directories
mkdir -p uploads rag_database logs static
mkdir -p uploads/temp uploads/sessions

# Copy environment file if not exists
if [ ! -f .env ]; then
    cp .env.example .env
    echo "✅ Created .env file - please edit it with your API keys"
fi

# Create sample RAG data if needed
if [ ! -f rag_database/Full_Med_Dataset.json ]; then
    echo '[
  {
    "Medicine Name": "Napa Extra",
    "Brand Name": "Napa",
    "Generic": "Paracetamol 500mg + Caffeine 65mg",
    "Company Name": "Beximco Pharma",
    "Current Price": "50"
  }
]' > rag_database/Full_Med_Dataset.json
    echo "✅ Created sample medicine database"
fi

# Build and start containers
echo "🐳 Starting Docker containers..."
docker compose up -d --build

# Wait for services to be ready
echo "⏳ Waiting for services to be ready..."
sleep 10

# Run migrations
echo "📦 Running database migrations..."
docker compose exec api alembic upgrade head

# Create admin user
echo "👑 Creating admin user..."
docker compose exec api python -c "
from app.core.database import SessionLocal
from app.models.user import User
from app.core.security import get_password_hash
import uuid

db = SessionLocal()
if not db.query(User).filter(User.email == 'admin@medgpt.com').first():
    admin = User(
        id=uuid.uuid4(),
        user_id='admin_001',
        name='Admin User',
        email='admin@medgpt.com',
        password_hash=get_password_hash('Admin123!'),
        role='admin',
        is_verified=True,
        is_superuser=True
    )
    db.add(admin)
    db.commit()
    print('✅ Admin user created')
else:
    print('✅ Admin user already exists')
"

echo "✅ Setup complete!"
echo ""
echo "📱 Services available at:"
echo "   API: http://localhost:7000"
echo "   Docs: http://localhost:7000/docs"
echo "   MinIO Console: http://localhost:9001 (minioadmin/minioadmin123)"
echo "   Flower: http://localhost:5555"
echo ""
echo "📝 Default admin credentials:"
echo "   Email: admin@medgpt.com"
echo "   Password: Admin123!"
echo ""
echo "🔍 Useful commands:"
echo "   docker compose logs -f    # View all logs"
echo "   docker compose down       # Stop all containers"
echo "   docker compose restart    # Restart all containers"