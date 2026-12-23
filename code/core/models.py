from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models


class CampusBuilding(models.Model):
    """Gedung & fasilitas utama pada fitur Peta Kampus Interaktif."""

    CATEGORY_CHOICES = [
        ('academic', 'Gedung Kuliah'),
        ('lab', 'Laboratorium'),
        ('library', 'Perpustakaan'),
        ('admin', 'Rektorat & Administrasi'),
        ('facility', 'Fasilitas Kampus'),
    ]

    code = models.CharField('kode gedung', max_length=15, unique=True)
    name = models.CharField('nama gedung', max_length=120)
    category = models.CharField(
        'kategori', max_length=20, choices=CATEGORY_CHOICES, default='academic'
    )
    description = models.TextField('deskripsi', default='-')
    address = models.CharField(
        'alamat / zona',
        max_length=200,
        default='Kampus Pusat Jl. Imam Bonjol No. 207, Semarang',
    )
    latitude = models.FloatField('latitude', default=-6.9826)
    longitude = models.FloatField('longitude', default=110.4091)
    map_x = models.IntegerField('posisi X denah (0-100)', default=50)
    map_y = models.IntegerField('posisi Y denah (0-100)', default=50)
    floors = models.PositiveSmallIntegerField('jumlah lantai', default=1)
    facilities = models.CharField(
        'fasilitas utama', max_length=255, default='WiFi Kampus, AC, Proyektor'
    )
    open_hours = models.CharField(
        'jam operasional', max_length=60, default='07:00 - 21:00 WIB'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['code']
        indexes = [
            models.Index(fields=['category'], name='idx_building_category'),
        ]

    def clean(self):
        if not (-90 <= self.latitude <= 90):
            raise ValidationError('Latitude harus berada di antara -90 hingga 90.')
        if not (-180 <= self.longitude <= 180):
            raise ValidationError('Longitude harus berada di antara -180 hingga 180.')
        if not (0 <= self.map_x <= 100 and 0 <= self.map_y <= 100):
            raise ValidationError('Koordinat denah (map_x, map_y) harus 0 hingga 100.')

    def __str__(self):
        return f'{self.code} - {self.name}'


class CampusRoom(models.Model):
    """Ruang kelas, laboratorium, dan aula di dalam gedung kampus."""

    ROOM_TYPES = [
        ('classroom', 'Ruang Teori'),
        ('lab', 'Laboratorium Komputer'),
        ('auditorium', 'Auditorium / Aula'),
        ('discussion', 'Ruang Diskusi'),
    ]

    building = models.ForeignKey(
        CampusBuilding, on_delete=models.CASCADE, related_name='rooms'
    )
    code = models.CharField('kode ruang', max_length=25, unique=True)
    name = models.CharField('nama ruang', max_length=120)
    floor = models.PositiveSmallIntegerField('lantai', default=1)
    capacity = models.PositiveIntegerField('kapasitas kursi', default=40)
    room_type = models.CharField(
        'jenis ruang', max_length=20, choices=ROOM_TYPES, default='classroom'
    )
    is_active = models.BooleanField('aktif', default=True)

    class Meta:
        ordering = ['code']
        indexes = [
            models.Index(fields=['room_type'], name='idx_room_type'),
        ]

    def clean(self):
        if self.building_id and self.floor > self.building.floors:
            raise ValidationError(
                f'Lantai ruang ({self.floor}) melebihi jumlah lantai gedung ({self.building.floors}).'
            )

    def __str__(self):
        return f'{self.code} ({self.name})'


class Course(models.Model):
    """Mata kuliah dalam sistem LMS Kampus."""

    code = models.CharField(
        'kode matkul', max_length=20, unique=True, null=True, blank=True
    )
    name = models.CharField('nama matkul', max_length=100)
    description = models.TextField('deskripsi', default='-')
    credits = models.PositiveSmallIntegerField('jumlah SKS', default=3)
    semester = models.PositiveSmallIntegerField('semester', default=4)
    price = models.IntegerField('harga', default=10000)
    image = models.ImageField(upload_to='courses/', null=True, blank=True)
    teacher = models.ForeignKey(User, on_delete=models.RESTRICT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['semester'], name='idx_course_semester'),
            models.Index(fields=['price'], name='idx_course_price'),
        ]

    def clean(self):
        if self.price < 0:
            raise ValidationError('Harga mata kuliah tidak boleh negatif.')
        if not (1 <= self.credits <= 8):
            raise ValidationError('Jumlah SKS harus antara 1 sampai 8.')

    def __str__(self):
        return f'{self.code} - {self.name}' if self.code else self.name


class CourseMember(models.Model):
    """Pendaftaran mahasiswa dan asisten pada mata kuliah."""

    ROLE_CHOICES = [('std', 'Siswa'), ('ast', 'Asisten')]

    course_id = models.ForeignKey(Course, on_delete=models.CASCADE)
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    roles = models.CharField(max_length=3, default='std', choices=ROLE_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['course_id', 'user_id'], name='unique_course_user'
            )
        ]

    def __str__(self):
        return f'{self.course_id}: {self.user_id}'


class CourseContent(models.Model):
    """Materi belajar hierarkis (modul, video, lampiran)."""

    name = models.CharField('judul konten', max_length=200)
    description = models.TextField(default='-')
    video_url = models.CharField(max_length=200, null=True, blank=True)
    file_attachment = models.FileField(upload_to='materials/', null=True, blank=True)
    course_id = models.ForeignKey(Course, on_delete=models.CASCADE)
    parent_id = models.ForeignKey(
        'self', on_delete=models.CASCADE, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        if self.parent_id_id and self.parent_id.course_id_id != self.course_id_id:
            raise ValidationError('Induk materi harus dari course yang sama.')
        if self.pk and self.parent_id_id == self.pk:
            raise ValidationError('Materi tidak boleh menjadi induknya sendiri.')

    def __str__(self):
        return self.name


class Comment(models.Model):
    """Komentar diskusi peserta pada materi belajar."""

    content_id = models.ForeignKey(CourseContent, on_delete=models.CASCADE)
    member_id = models.ForeignKey(CourseMember, on_delete=models.CASCADE)
    comment = models.TextField('komentar')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        if self.content_id_id and self.member_id_id:
            if self.content_id.course_id_id != self.member_id.course_id_id:
                raise ValidationError('Member dan konten harus dari course yang sama.')

    def __str__(self):
        return self.comment[:60]


class Completion(models.Model):
    """Status penyelesaian materi belajar oleh peserta."""

    member_id = models.ForeignKey(CourseMember, on_delete=models.CASCADE)
    content_id = models.ForeignKey(CourseContent, on_delete=models.CASCADE)
    last_update = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['member_id', 'content_id'], name='unique_member_content'
            )
        ]

    def clean(self):
        if self.content_id_id and self.member_id_id:
            if self.content_id.course_id_id != self.member_id.course_id_id:
                raise ValidationError('Member dan konten harus dari course yang sama.')

    def __str__(self):
        return f'Member {self.member_id_id}: konten {self.content_id_id}'


class CourseSchedule(models.Model):
    """Jadwal mingguan mata kuliah yang terhubung ke Ruang & Peta Kampus."""

    DAY_CHOICES = [
        (1, 'Senin'),
        (2, 'Selasa'),
        (3, 'Rabu'),
        (4, 'Kamis'),
        (5, 'Jumat'),
        (6, 'Sabtu'),
        (7, 'Minggu'),
    ]
    SESSION_CHOICES = [
        ('lecture', 'Kuliah Teori'),
        ('lab', 'Praktikum Lab'),
        ('responsi', 'Responsi / Diskusi'),
    ]

    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name='schedules'
    )
    room = models.ForeignKey(
        CampusRoom,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='schedules',
    )
    day_of_week = models.PositiveSmallIntegerField('hari', choices=DAY_CHOICES)
    start_time = models.TimeField('jam mulai')
    end_time = models.TimeField('jam selesai')
    session_type = models.CharField(
        'jenis sesi', max_length=20, choices=SESSION_CHOICES, default='lecture'
    )
    notes = models.CharField('catatan sesi', max_length=160, blank=True, default='')

    class Meta:
        ordering = ['day_of_week', 'start_time']
        indexes = [
            models.Index(
                fields=['day_of_week', 'start_time'], name='idx_schedule_day_time'
            ),
        ]

    def clean(self):
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValidationError('Jam selesai harus lebih besar dari jam mulai.')
        if self.room_id and self.day_of_week and self.start_time and self.end_time:
            clashes = CourseSchedule.objects.filter(
                room_id=self.room_id,
                day_of_week=self.day_of_week,
                start_time__lt=self.end_time,
                end_time__gt=self.start_time,
            )
            if self.pk:
                clashes = clashes.exclude(pk=self.pk)
            if clashes.exists():
                conflict = clashes.select_related('course').first()
                raise ValidationError(
                    f'Jadwal ruangan bentrok dengan mata kuliah {conflict.course.name} '
                    f'({conflict.start_time:%H:%M}-{conflict.end_time:%H:%M}).'
                )

    def __str__(self):
        return f'{self.get_day_of_week_display()} {self.start_time:%H:%M} - {self.course.name}'


class AcademicEvent(models.Model):
    """Kalender akademik, jadwal UTS/UAS, deadline tugas, dan agenda kampus."""

    EVENT_TYPES = [
        ('exam', 'Ujian (UTS / UAS)'),
        ('assignment', 'Deadline Tugas'),
        ('seminar', 'Seminar & Workshop'),
        ('holiday', 'Libur Akademik'),
        ('announcement', 'Agenda Kampus'),
    ]

    title = models.CharField('judul agenda', max_length=150)
    description = models.TextField('deskripsi', default='-', blank=True)
    event_type = models.CharField(
        'jenis agenda', max_length=20, choices=EVENT_TYPES, default='announcement'
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='events',
    )
    building = models.ForeignKey(
        CampusBuilding,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='events',
    )
    start_date = models.DateTimeField('waktu mulai')
    end_date = models.DateTimeField('waktu selesai')
    is_important = models.BooleanField('prioritas penting', default=False)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['start_date']
        indexes = [
            models.Index(
                fields=['event_type', 'start_date'], name='idx_event_type_date'
            ),
        ]

    def clean(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError(
                'Waktu selesai agenda tidak boleh sebelum waktu mulai.'
            )

    def __str__(self):
        return f'{self.title} ({self.get_event_type_display()})'


class StudyTask(models.Model):
    """Target belajar & pengingat tugas pribadi per pengguna (terproteksi Auth)."""

    PRIORITY_CHOICES = [
        ('low', 'Rendah'),
        ('medium', 'Sedang'),
        ('high', 'Tinggi'),
    ]
    STATUS_CHOICES = [
        ('todo', 'Belum Mulai'),
        ('in_progress', 'Sedang Dikerjakan'),
        ('done', 'Selesai'),
    ]

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='study_tasks'
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='study_tasks',
    )
    title = models.CharField('judul target / tugas', max_length=150)
    notes = models.TextField('catatan', blank=True, default='')
    due_date = models.DateField('target selesai', null=True, blank=True)
    priority = models.CharField(
        'prioritas', max_length=10, choices=PRIORITY_CHOICES, default='medium'
    )
    status = models.CharField(
        'status', max_length=15, choices=STATUS_CHOICES, default='todo'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['due_date', '-created_at']

    def __str__(self):
        return f'{self.user.username}: {self.title}'


class RevokedToken(models.Model):
    """Daftar JTI JWT yang sudah di-logout / dibatalkan sebelum kedaluwarsa."""

    jti = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['expires_at'], name='idx_revoked_expires'),
        ]

    def __str__(self):
        return self.jti
