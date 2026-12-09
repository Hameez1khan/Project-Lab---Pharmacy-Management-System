from datetime import timedelta
from pathlib import Path
import sqlite3
from unittest.mock import patch
from uuid import uuid5, NAMESPACE_URL
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from core.models import User, Prescription, Sale
from core.inventory import products_with_stock
from core.sales import checkout

NAMES=['Anna Kovacs','Bence Nagy','Eszter Toth','Daniel Szabo','Zsofia Varga','Mate Kiss','Lilla Farkas','Adam Balogh','Reka Molnar','Peter Nemeth','Judit Horvath','Gabor Takacs','Sara Ahmed','Omar Hassan','Mariam Ali','Hassan Raza','Amina Khan','Bilal Malik']

class Command(BaseCommand):
    help='Populate fictional prescription customers through normal checkout.'

    def handle(self,*args,**options):
        db=Path(settings.DATABASES['default']['NAME'])
        backup=db.with_name(db.stem+'-before-prescriptions-'+timezone.now().strftime('%Y%m%d%H%M%S')+'.sqlite3')
        with sqlite3.connect(str(db)) as source, sqlite3.connect(str(backup)) as target:
            source.backup(target)
        actor=User.objects.filter(role='admin',is_active=True).first()
        if not actor:raise CommandError('Administrator required')
        now=timezone.now()
        created=0
        with transaction.atomic():
            for record in Prescription.objects.filter(customer_name='Demo Customer'):
                record.customer_name='Anna Kovacs'
                record.save(update_fields=['customer_name'])
            for i,name in enumerate(NAMES):
                token=uuid5(NAMESPACE_URL,f'khalis-rx-population-v1-{i}')
                if Sale.objects.filter(token=token).exists():continue
                quantity=1+i%3
                product=products_with_stock().filter(active=True,prescription_required=True,usable_stock__gte=quantity).order_by('-usable_stock').first()
                if not product:raise CommandError('Insufficient prescription stock; rolled back.')
                stamp=now-timedelta(hours=(len(NAMES)-i)*5)
                with patch('django.utils.timezone.now',return_value=stamp):
                    checkout([{'product_id':product.pk,'quantity':quantity}], 'card' if i%2 else 'cash',actor,token,name,str(200000000+i*7919))
                created+=1
        self.stdout.write(f'Added {created} prescription sales. Backup: {backup}')
