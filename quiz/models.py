from django import forms
from django.db import models
# from student.models import Student
from users.models import Profile, NewUser
from cloudinary.models import CloudinaryField
# from sms.models import Courses as smscourses
from tinymce.models import HTMLField

# from sms.models import Courses
from sms.models import Session, Term, ExamType


class Course(models.Model):

    learning_objectives = models.TextField(blank=True,null=True,default='Input your learning objectives')
    ai_question_num = models.PositiveIntegerField(default=500,verbose_name="Number of AI Questions", blank=True, null=True)
    
    room_name = models.CharField(max_length=100, blank=True, null=True)
    schools = models.ForeignKey("quiz.School", on_delete=models.SET_NULL, related_name='course', blank=True, null=True, db_index=True)
    course_name = models.ForeignKey("sms.Courses", on_delete=models.SET_NULL, blank=True, null=True, db_index=True)
    question_number = models.PositiveIntegerField(blank=True, null=True)
    course_pay = models.BooleanField(default=False)
    full_screen = models.BooleanField(default=False)
    total_marks = models.PositiveIntegerField(blank=True, null=True)
    session = models.ForeignKey("sms.Session", on_delete=models.SET_NULL, blank=True, null=True, db_index=True)
    term = models.ForeignKey("sms.Term", on_delete=models.SET_NULL, blank=True, null=True, db_index=True)
    exam_type = models.ForeignKey(ExamType, on_delete=models.SET_NULL, blank=True, null=True, db_index=True)

    num_attemps = models.PositiveIntegerField(default=4)
    fullscreencounter = models.PositiveIntegerField(default=3)
    show_questions = models.PositiveIntegerField(default=10)
    duration_minutes = models.PositiveIntegerField(default=10)
    created = models.DateTimeField(auto_now_add=True, blank=True, null=True)
    updated = models.DateTimeField(auto_now=True, blank=True, null=True)
    id = models.AutoField(primary_key=True)

    class Meta:
        verbose_name = 'Exam'
        verbose_name_plural = 'Exams'
        ordering = ['course_name__title']
        indexes = [
            models.Index(fields=['schools']),
            models.Index(fields=['course_name']),
            models.Index(fields=['session']),
            models.Index(fields=['term']),
            models.Index(fields=['exam_type']),
        ]
        # unique_together can be uncommented and applied if needed for preventing duplicates:
        # unique_together = ('course_name', 'session', 'term', 'schools', 'exam_type')

    def save(self, *args, **kwargs):
        if self.total_marks != self.show_questions:
            self.show_questions = self.total_marks
        super().save(*args, **kwargs)

    def __str__(self):
        try:
            school = self.schools or "No School"
            course_name = self.course_name or "No Course"
            session = self.session or "No Session"
            term = self.term or "No Term"
            exam_type = self.exam_type or "No Exam Type"
            # return f'{school} - {course_name} - {session} - {term} - {exam_type}'
            return f'{course_name} - {session} - {term} - {exam_type}'
        
        except Exception:
            return f'Course ID {self.id}'


    def get_questions(self):
        return self.question_set.all()[:self.show_questions]


from django.core.exceptions import ValidationError


class CourseGrade(models.Model):
    schools = models.ForeignKey(
        "quiz.School",
        on_delete=models.SET_NULL,
        related_name='coursegrade',
        blank=True, null=True, db_index=True,
    )
    name = models.CharField(max_length=140, blank=True, null=True, db_index=True)

    # Session and Term
    session = models.ForeignKey(
        'sms.Session',
        on_delete=models.SET_NULL,
        null=True, blank=True,
    )
    term = models.ForeignKey(
        'sms.Term',
        on_delete=models.SET_NULL,
        null=True, blank=True,
    )

    # Both optional — a class can be created as an empty shell first
    students = models.ManyToManyField(
        NewUser,
        related_name='course_grades',
        blank=True,
    )
    subjects = models.ManyToManyField(
        Course,
        related_name='course_grade',
        blank=True,          # ← ADDED
    )
    form_teacher = models.ManyToManyField(
        'teacher.Teacher',
        blank=True,
        related_name='form_teacher_classes',
    )
    is_active = models.BooleanField(default=True, db_index=True)
    id = models.AutoField(primary_key=True)

    class Meta:
        verbose_name = 'Student class'
        verbose_name_plural = 'student classes'

    def __str__(self):
        return self.name if self.name else 'Unnamed Class'




from django.db.models.signals import post_save
from django.dispatch import receiver

@receiver(post_save, sender=CourseGrade)
def sync_students_class_label(sender, instance, **kwargs):
    """
    Keep NewUser.student_class (the denormalized string) in sync
    with CourseGrade.name whenever a class is renamed.
    """
    if instance.name:
        instance.students.update(student_class=instance.name)


class School(models.Model):
    name = models.CharField(max_length=255, db_index=True)
    school_name = models.CharField(max_length=255, db_index=True)
    next_term_date = models.DateField(blank=True, null=True)
    course_pay = models.BooleanField(default=False, db_index=True)
    customer = models.BooleanField(default=True, db_index=True)

    school_motto = models.CharField(max_length=255, blank=True, null=True)
    school_address = models.CharField(max_length=355, blank=True, null=True)
    portfolio = models.CharField(max_length=255, blank=True, null=True)

    logo = CloudinaryField('school_logos', blank=True, null=True)
    principal_signature = CloudinaryField('principal_signatures', blank=True, null=True)

    # -------------------------------
    # Custom score parameters per school
    # -------------------------------
    max_ca_score = models.DecimalField(
        max_digits=5, decimal_places=1, default=10.0, help_text="Maximum CA score"
    )
    max_midterm_score = models.DecimalField(
        max_digits=5, decimal_places=1, default=30.0, help_text="Maximum Midterm score"
    )
    max_exam_score = models.DecimalField(
        max_digits=5, decimal_places=1, default=60.0, help_text="Maximum Exam score"
    )

    # -------------------------------
    # Class-based score control
    # -------------------------------

    junior_midterm_score = models.DecimalField(max_digits=5, decimal_places=1, default=30.0)
    junior_exam_score    = models.DecimalField(max_digits=5, decimal_places=1, default=60.0)

    senior_midterm_score = models.DecimalField(max_digits=5, decimal_places=1, default=20.0)
    senior_exam_score    = models.DecimalField(max_digits=5, decimal_places=1, default=70.0)


    created = models.DateTimeField(auto_now_add=True, blank=True, null=True)
    updated = models.DateTimeField(auto_now=True, blank=True, null=True)

    # Grading system fields
    A_min = models.IntegerField(default=81)
    A_max = models.IntegerField(default=100)
    B_min = models.IntegerField(default=66)
    B_max = models.IntegerField(default=80)
    C_min = models.IntegerField(default=56)
    C_max = models.IntegerField(default=65)
    P_min = models.IntegerField(default=46)
    P_max = models.IntegerField(default=55)
    F_min = models.IntegerField(default=0)
    F_max = models.IntegerField(default=45)

    # Grading comments
    A_comment = models.CharField(max_length=255, blank=True, null=True, default='Excellent performance')
    B_comment = models.CharField(max_length=255, blank=True, null=True, default='Good')
    C_comment = models.CharField(max_length=255, blank=True, null=True, default='Gredit')
    P_comment = models.CharField(max_length=255, blank=True, null=True, default='Pass')
    F_comment = models.CharField(max_length=255, blank=True, null=True, default='Fail')

    # Report card feature toggles
    show_psychomotor    = models.BooleanField(default=True)
    show_affective      = models.BooleanField(default=True)
    show_form_teacher_comment = models.BooleanField(default=True)
    show_principal_comment    = models.BooleanField(default=True)
    show_position       = models.BooleanField(default=True)
    principal_name = models.CharField(max_length=255, blank=True, null=True,
                                      default='Abubakar Ilani')


    def __str__(self):
        return f"{self.school_name}"

    class Meta:
        indexes = [
            models.Index(fields=['name']),
            models.Index(fields=['school_name']),
            models.Index(fields=['course_pay']),
            models.Index(fields=['customer']),
        ]

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)

        # Create defaults only when the school is new
        if is_new:
            Session.create_defaults_for_school(self)
            Term.create_defaults_for_school(self)
            ExamType.create_defaults_for_school(self)    

    def clean(self):
        super().clean()  # This doesn't return anything, just validates individual fields

        # Use self.<field_name> to access the values (they are already set)
        jm = self.junior_midterm_score or 0
        je = self.junior_exam_score or 0
        sm = self.senior_midterm_score or 0
        se = self.senior_exam_score or 0

        if jm + je != 90:
            from django.core.exceptions import ValidationError
            raise ValidationError({
                'junior_midterm_score': 'Junior scores must total 90 (e.g., 30 midterm + 60 exam)',
                'junior_exam_score': 'Junior scores must total 90 (e.g., 30 midterm + 60 exam)',
            })

        if sm + se != 90:
            from django.core.exceptions import ValidationError
            raise ValidationError({
                'senior_midterm_score': 'Senior scores must total 90 (e.g., 20 midterm + 70 exam)',
                'senior_exam_score': 'Senior scores must total 90 (e.g., 20 midterm + 70 exam)',
            })



class GenerationJob(models.Model):
    JOB_STATUS = (
        ("pending", "Pending"),
        ("processing", "Processing"),
        ("completed", "Completed"),
        ("failed", "Failed"),
    )

    job_id = models.CharField(max_length=100, unique=True)
    status = models.CharField(max_length=20, choices=JOB_STATUS, default="pending")
    result = models.JSONField(null=True, blank=True)  # store list of question dicts
    error = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.job_id} - {self.status}"


from django.db import models
from django.db.models import F
from django.db.models import Sum
from django.db.models.signals import post_save, post_delete

            
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver

class StudentExamSession(models.Model):
    student = models.ForeignKey(Profile, on_delete=models.CASCADE)
    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    question_order = models.JSONField()
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('student', 'course')

    def __str__(self):
        return f"{self.course}"
    


class Question(models.Model):
    course = models.ForeignKey('Course', on_delete=models.SET_NULL, blank=True, null=True)
    # course = models.ForeignKey('Course', on_delete=models.CASCADE, blank=True, null=True)
    marks = models.PositiveIntegerField(default=1)
    question = HTMLField(blank=True, null=True)
    img_quiz = CloudinaryField('image', blank=True, null=True)

    option1 = HTMLField(blank=True, null=True)
    option2 = HTMLField(blank=True, null=True)
    option3 = HTMLField(blank=True, null=True)
    option4 = HTMLField(blank=True, null=True)

    OPTION_CHOICES = [
        ('Option1', 'Option1'),
        ('Option2', 'Option2'),
        ('Option3', 'Option3'),
        ('Option4', 'Option4'),
    ]
    answer = models.CharField(max_length=500, choices=OPTION_CHOICES, blank=True, null=True)

    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.course} | {(self.question or '')[:30]}"

    def save(self, *args, **kwargs):
        self.marks = 1
        super().save(*args, **kwargs)

        if self.course:
            self.course.question_number = Question.objects.filter(course=self.course).count()
            self.course.save(update_fields=["question_number"])

    def delete(self, *args, **kwargs):
        course = self.course
        super().delete(*args, **kwargs)
        if course:
            # Update question_number after deletion
            course.question_number = Question.objects.filter(course=course).count()
            course.save()

@receiver(post_delete, sender=Question)
def update_course_on_question_delete(sender, instance, **kwargs):
    if instance.course:
        update_course_fields(instance.course)

def update_course_fields(course):
    questions_count = Question.objects.filter(course=course).count()
    course.question_number = questions_count
    course.save()



from django.db import models


class Result(models.Model):
    student = models.ForeignKey(Profile, on_delete=models.CASCADE, db_index=True)
    exam = models.ForeignKey(Course, on_delete=models.CASCADE, db_index=True)
    schools = models.ForeignKey(School, on_delete=models.SET_NULL, related_name='courseschool', blank=True, null=True)
    marks = models.PositiveIntegerField()
    date = models.DateTimeField(auto_now=True)

    result_class = models.CharField(max_length=300, blank=True, null=True, db_index=True)
    session = models.ForeignKey("sms.Session", on_delete=models.SET_NULL, blank=True, null=True, db_index=True)
    term = models.ForeignKey("sms.Term", on_delete=models.SET_NULL, blank=True, null=True, db_index=True)
    exam_type = models.ForeignKey("sms.ExamType", on_delete=models.CASCADE, blank=True, null=True, db_index=True)

    created = models.DateTimeField(auto_now_add=True, blank=True, null=True)
    updated = models.DateTimeField(auto_now=True, blank=True, null=True)
    is_locked = models.BooleanField(default=False)

    class Meta:

        unique_together = ('student', 'exam', 'session', 'term', 'result_class', 'exam_type')
        indexes = [
            # For student report cards (by student, session, term)
            models.Index(fields=['student', 'session', 'term'], name='res_stu_ses_term'),
            # For leaderboard (by exam, marks descending)
            models.Index(fields=['exam', '-marks'], name='res_exam_marks'),
            # For school-wide reports (by school, session, term)
            models.Index(fields=['schools', 'session', 'term'], name='res_sch_ses_term'),
            # For the unique_together constraint (explicit index)
            models.Index(fields=['student', 'exam', 'session', 'term', 'result_class', 'exam_type'], name='res_unique_key'),
        ]
  
    def __str__(self):
        return f"{self.student}---{self.exam.course_name}---{self.exam_type}---{self.marks}"


# models.py

class StudentAnswer(models.Model):
    result = models.ForeignKey(Result, on_delete=models.CASCADE, related_name='answers')
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    selected_answer = models.CharField(max_length=200)
    is_correct = models.BooleanField()
    submitted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.result.student.user.username} | Q{self.question.id} | {self.selected_answer}"


from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.core.cache import cache

@receiver(post_delete, sender=Result)
def clear_result_cache(sender, instance, **kwargs):
    user_id = instance.student.user_id
    cache.delete(f"user_exam_data:{user_id}")
    cache.delete(f"user_results:{user_id}")
    cache.delete(f"graded:{instance.exam_id}:{user_id}")