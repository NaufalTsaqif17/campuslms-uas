import csv
from pathlib import Path
from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from core.models import Course, CourseMember


class Command(BaseCommand):
    help = 'Impor CSV demo dengan pencocokan username dan nama course.'

    def add_arguments(self, parser):
        parser.add_argument('--directory', default=str(settings.BASE_DIR / 'csv_data'))

    @transaction.atomic
    def handle(self, *args, **options):
        directory = Path(options['directory'])

        def read(name):
            with (directory / name).open(encoding='utf-8-sig', newline='') as f:
                return list(csv.DictReader(f))

        try:
            for row in read('user-data.csv'):
                user, created = User.objects.get_or_create(
                    username=row['username'], defaults={'email': row['email']}
                )
                if created:
                    user.set_password(row['password'])
                    user.save(update_fields=['password'])
            for row in read('course-data.csv'):
                teacher = User.objects.get(username=row['teacher_username'])
                if int(row['price']) < 0:
                    raise ValueError('Harga tidak boleh negatif')
                Course.objects.update_or_create(
                    name=row['name'],
                    defaults={
                        'description': row['description'],
                        'price': int(row['price']),
                        'teacher': teacher,
                    },
                )
            for row in read('member-data.csv'):
                if row['roles'] not in ['std', 'ast']:
                    raise ValueError('Role harus std atau ast')
                CourseMember.objects.update_or_create(
                    course_id=Course.objects.get(name=row['course_name']),
                    user_id=User.objects.get(username=row['username']),
                    defaults={'roles': row['roles']},
                )
        except (
            OSError,
            KeyError,
            ValueError,
            User.DoesNotExist,
            Course.DoesNotExist,
            Course.MultipleObjectsReturned,
        ) as exc:
            raise CommandError(f'Impor dibatalkan: {exc}') from exc
        self.stdout.write(
            self.style.SUCCESS('Impor selesai. Cek User, Course, dan CourseMember di admin.')
        )
