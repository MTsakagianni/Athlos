from io import BytesIO
from urllib.parse import urlencode

from django.conf import settings
from django.db import transaction
from django.db.models import Prefetch
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required

from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.http import require_POST

from shop.models import Product

from .models import (
    ChallengeProgress, ChallengeRecommendation, CoachProofVideo, CoachQuestion, coach_video_path,
)

from pathlib import Path

from django.utils import timezone

from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from .forms import ContactForm

# Curated coursework selection: preserve the chosen products and display order.
SPORTS_BEST_SELLERS = (
    ("optimum-nutrition-gold-standard-100-whey", "ON-GSW-CHO-900", "Gold Standard 100% Whey", "whey"),
    ("esn-ultrapure-creatine-monohydrate", "ESN-CREA-UNF-250", "Ultrapure Creatine Monohydrate", "creatine"),
    ("optimum-nutrition-amped-pre-workout-360g", "ON-AMPED-CITRUS-360", "AMPED Pre-Workout 360g", "amped"),
    ("animal-cuts-42-packs", "", "Cuts 42 Packs", "cuts"),
)


TRAINING_FEATURED = (
    ("rogue-s-2-squat-stand-20-infinity-matador", "products/athlete-dip-training.webp",
     "Adaptive athlete training on Rogue dip handles."),
    ("trx-home2-suspension-trainer", "products/trx-home2-training.webp",
     "Athlete squatting outdoors with a TRX suspension trainer."),
    ("corength-locking-doorway-pull-up-bar-6595-cm", "products/pull_up.png",
     "Woman doing a pull-up on a doorway pull-up bar."),
    ("adidas-training-mat-10mm", "",
     "Older athlete in a warrior pose on an Adidas training mat."),
)


def training_featured_products():
    products = (
        Product.objects.filter(
            slug__in=[slug for slug, _, _ in TRAINING_FEATURED],
            is_active=True,
        )
        .select_related("brand")
        .prefetch_related("images")
    )
    products_by_slug = {product.slug: product for product in products}
    cards = []

    for slug, image_path, image_alt in TRAINING_FEATURED:
        product = products_by_slug.get(slug)
        if product is None:
            continue
        if image_path:
            image = next(
                (photo for photo in product.images.all() if photo.image.name == image_path),
                None,
            )
            image_url = image.image.url if image else ""
        else:
            image_url = static("home/images/adidas-mat-yoga.webp")
        cards.append({
            "product": product,
            "display_name": product.name,
            "image_style": "training",
            "url": reverse("shop:product_detail", kwargs={"slug": product.slug}),
            "image_url": image_url,
            "image_alt": image_alt,
            "price": product.price,
        })

    return cards


# Variant SKUs keep each selected colour and its price linked together.
ORIGINALS_FEATURED = (
    ("athlos-heroine-backpack-25l", "ATH-BPK25-SND", "Heroine Backpack 25L — Sand", ""),
    ("athlos-squat-training-tank", "", "Squat Training Tank", "home/images/athlos-squat-tank.webp"),
    ("athlos-thermal-tumbler-12l", "ATH-TMB1200-CRM", "Thermal Tumbler 1.2L — Pearl Cream", ""),
    ("athlos-training-towel-50-100-cm", "ATH-TWL50100-COB", "Do Not Disturb Training Towel", ""),
)


def originals_featured_products():
    products = Product.objects.filter(
        slug__in=[row[0] for row in ORIGINALS_FEATURED], is_active=True,
    ).select_related("brand").prefetch_related("images", "variants")
    by_slug = {product.slug: product for product in products}
    cards = []
    for slug, sku, display_name, static_image in ORIGINALS_FEATURED:
        product = by_slug.get(slug)
        if product is None:
            continue
        variant = next((v for v in product.variants.all() if v.sku == sku and v.is_active), None)
        # Do not silently substitute a different colour when a selection is retired.
        if sku and variant is None:
            continue
        photos = list(product.images.all())
        photo = next((photo for photo in photos if variant and photo.variant_id == variant.pk), None)
        image_url = variant.image.url if variant and variant.image else ""
        image_alt = variant.alt_text if variant else product.name
        if slug == "athlos-training-towel-50-100-cm" and photo:
            image_url, image_alt = photo.image.url, photo.alt_text
        if static_image:
            image_url = static(static_image)
            image_alt = "Blue ATHLOS tank with When life gets heavy squat that shit slogan."
        url = reverse("shop:product_detail", kwargs={"slug": slug})
        if variant:
            url += "?" + urlencode({"variant": variant.sku})
        cards.append({
            "product": product, "display_name": display_name,
            "image_style": "originals-towel" if slug == "athlos-training-towel-50-100-cm" else "originals",
            "url": url, "image_url": image_url, "image_alt": image_alt or product.name,
            "price": variant.effective_price if variant else product.price,
        })
    return cards

def about(request):
    return render(request, "home/about.html")

def contact(request):
    form = ContactForm(request.POST if request.method == "POST" else None)
    submitted = form.is_valid()

    return render(request, "home/contact.html", {
        "form": ContactForm() if submitted else form,
        "submitted": submitted,
        "submitted_details": form.cleaned_data if submitted else None,
    })


def index(request):
    """Display the home page with curated catalogue selections."""
    products = (
        Product.objects.filter(
            slug__in=[slug for slug, _, _, _ in SPORTS_BEST_SELLERS],
            is_active=True,
        )
        .select_related("brand")
        .prefetch_related("images", "variants")
    )
    products_by_slug = {product.slug: product for product in products}
    best_sellers = []

    for slug, sku, display_name, image_style in SPORTS_BEST_SELLERS:
        product = products_by_slug.get(slug)
        if product is None:
            continue
        variants = [option for option in product.variants.all() if option.is_active]
        variant = next((option for option in variants if option.sku == sku), None)
        # A retired selection falls back to another active option of this product.
        if sku and variant is None:
            variant = next(iter(variants), None)
        image = next(
            (photo for photo in product.images.all() if photo.variant_id is None),
            None,
        )
        image_url = image.image.url if image else ""
        image_alt = image.alt_text if image else product.name
        url = reverse("shop:product_detail", kwargs={"slug": product.slug})
        if variant is not None:
            if variant.image:
                image_url = variant.image.url
                image_alt = variant.alt_text or product.name
            # SKU links ensure the displayed photo and price open the same option.
            url += "?" + urlencode({"variant": variant.sku})
        # The home-only cutout removes the grey surround without changing catalogue photos.
        if image_style == "creatine" and variant and variant.sku == sku:
            image_url = static("home/images/esn-creatine-250g-cutout.webp")
        best_sellers.append({
            "product": product,
            "display_name": display_name,
            "image_style": image_style,
            "url": url,
            "image_url": image_url,
            "image_alt": image_alt,
            "price": variant.effective_price if variant else product.price,
        })

    return render(request, "home/index.html", {
        "sports_best_sellers": best_sellers,
        "training_featured": training_featured_products(),
        "originals_featured": originals_featured_products(),
    })

ATHLOS_GUIDES = [
    # 01 · First Pull-Up
    (
        "Earn the rep. Don't borrow it from momentum.",
        "Show me one assisted rep you can control from start to finish. "
        "If you lose control on the way down, tell me where it happens. "
        "We'll work on that part first.",
        "https://www.youtube.com/watch?v=HRV5YKKaeVw",
    ),
    # 02 · 10 Push-Ups
    (
        "Ten clean reps. No shortcuts.",
        "Show me how many clean push-ups you can do today. "
        "If you need to start with your hands on a bench, do it. "
        "Tell me where your form changes and we'll build from there.",
        "https://www.youtube.com/watch?v=_l3ySVKYVJ8",
    ),
    # 03 · Carry Your Groceries in One Trip
    (
        "All the bags. One trip. Make it look easy.",
        "I want you to carry the bags without fighting for your balance. "
        "We'll practise with farmer's carries and work on your deadlift so "
        "picking the bags up feels as controlled as carrying them. "
        "Tell me what gets tired first: your grip or your shoulders.",
        "https://www.youtube.com/watch?v=SFQXFQwGnxE",
    ),
    # 04 · First 5K
    (
        "The finish line doesn't care how fast you started.",
        "Pick a route you'd actually like to go back to. "
        "Start with a pace you can talk at and walk when you need to. "
        "Afterwards, tell me where you felt comfortable and where it got hard.",
        "https://www.youtube.com/watch?v=_1b-0Vlmfa4",
    ),
    # 05 · 5 Strict Pull-Ups
    (
        "One was proof. Five takes practice.",
        "Show me your best clean set. I want to see the last rep as much "
        "as the first. Tell me where you start to swing and we'll decide "
        "how to build toward five.",
        "https://www.youtube.com/watch?v=HRV5YKKaeVw",
    ),
    # 06 · First 10K
    (
        "Run the first half like you still owe me the second.",
        "Tell me how your 5K felt before we add distance. "
        "On your next longer run, start easy enough to finish in control. "
        "Log how the last stretch felt. That's what I want to see.",
        "https://www.youtube.com/watch?v=reRvO3r_Jpg",
    ),
    # 07 · Take the Stairs for 7 Days
    (
        "The stairs are right there.",
        "For seven days, take the stairs when it's practical for you. "
        "Pick one everyday place where you usually take the lift and start there. "
        "At the end of the week, tell me when taking the stairs stopped "
        "feeling like a decision.",
        "https://www.youtube.com/watch?v=YhbuPgzZL8I",
    ),
    # 08 · River Trekking in Acheron
    (
        "You ran the kilometres. Now get your feet wet.",
        "Press play and see where your next ATHLOS could take you. "
        "Pick a guided outing and check the route and conditions with your guide "
        "before you go. When you're back, tell me which part of the river "
        "you'd go back for.",
        "https://www.youtube.com/watch?v=yUFKa7Z6lSA",
    ),
    # 09 · 10 Strict Pull-Ups
    (
        "Make the tenth rep look like the first.",
        "Show me where you are now. If the last reps are getting messy, "
        "stop at the last clean one and log that number. "
        "We'll build your next round of training from what you can repeat.",
        "https://www.youtube.com/watch?v=HRV5YKKaeVw",
    ),
    # 10 · Rock Climbing in Meteora
    (
        "You've built the strength. Look where it can take you.",
        "Look at those rocks for a minute. Then choose a guided first climb "
        "and tell the instructor what experience you have. "
        "After the climb, tell me what surprised you most: the height, "
        "the movement, or the view.",
        "https://www.youtube.com/watch?v=gUDkT50vXKQ",
    ),
    # 11 · First Marathon
    (
        "When it's your turn, cheer for the runner next to you.",
        "Watch what happens when someone is struggling near the finish. "
        "Then tell me what your running looks like right now. "
        "We'll build the plan from there. When you cross your finish line, "
        "I want to hear who helped you get there.",
        "https://www.youtube.com/watch?v=SeTk-EkcKLc",
    ),
    # 12 · Pass Internet Programming
    (
        "I will lose my sleep. You will lose grades.",
        "So you ran a marathon and thought you’d reached the summit? Open your "
        "Django project. I’m going to pick a line of code, and you’re going to "
        "tell me what it does, why it’s there, and what breaks if I delete it.\n\n"
        "While you’re here, tell me what the application, transport, and network "
        "layers each do. And what does a three-way handshake do? What about a "
        "four-way handshake? You remember those from Operating Systems and "
        "Cybersecurity Fundamentals, right? No? Go back and do them again.\n\n"
        "And yes, use AI, but don’t use AI. I’ll ask the questions and we’ll see "
        "how that went. One last thing: good coding manners. ZERO code repetition. "
        "I will lose my sleep. You will lose grades. Still standing after the Q&A? "
        "Fine! Go and drink responsibly now.",
        "https://www.youtube.com/watch?v=KXw8CRapg7k&list=RDKXw8CRapg7k&start_radio=1",
    ),
]
    
ATHLOS_CHALLENGES = [
    ("First Pull-Up", "The Foothills"),
    ("10 Push-Ups", ""),
    ("Carry Your Groceries in One Trip", ""),
    ("First 5K", ""),
    ("5 Strict Pull-Ups", "The Ascent"),
    ("First 10K", ""),
    ("Take the Stairs for 7 Days", ""),
    ("River Trekking in Acheron", ""),
    ("10 Strict Pull-Ups", "Advanced"),
    ("Rock Climbing in Meteora", ""),
    ("First Marathon", ""),
    ("Pass Internet Programming", "The Summit"),
]


def my_athlos(request):
    stops = [
        {
            "title": title,
            "section": section,
            "quote": quote,
            "plan": plan,
            "video_url": video_url,
        }
        for (title, section), (quote, plan, video_url)
        in zip(ATHLOS_CHALLENGES, ATHLOS_GUIDES, strict=True)
    ]
    stops[-1]["postscript"] = (
        "P.S. Air and water signs have already failed. "
        "If you need extra guidance, pray to Astronio."
    )

    recommendations = ChallengeRecommendation.objects.prefetch_related(
        Prefetch(
            "products",
            queryset=Product.objects.filter(is_active=True)
            .order_by("name", "pk")
            .prefetch_related("images", "variants"),
        )
    )
    recommendations_by_stop = {
        recommendation.stop_number: recommendation
        for recommendation in recommendations
    }

    for stop_number, stop in enumerate(stops, start=1):
        recommendation = recommendations_by_stop.get(stop_number)
        if recommendation is None:
            continue

        cards = []
        for product in recommendation.products.all():
            photo = next(
                (photo.image for photo in product.images.all()
                 if photo.variant_id is None and photo.image),
                None,
            )
            if photo is None:
                photo = next(
                    (variant.image for variant in product.variants.all()
                     if variant.is_active and variant.image),
                    None,
                )

            cards.append({
                "name": product.name,
                "slug": product.slug,
                "image_url": photo.url if photo else "",
            })

        stop["recommended_products"] = cards
        stop["recommendation_note"] = recommendation.note

    if request.user.is_authenticated:
        questions_by_title = {}
        for question in CoachQuestion.objects.filter(member=request.user):
            questions_by_title.setdefault(question.challenge_title, []).append(question)

        for stop in stops:
            stop["coach_questions"] = questions_by_title.get(stop["title"], [])

    completed_stops = set()
    if request.user.is_authenticated:
        completed_stops = set(
            ChallengeProgress.objects.filter(
                user=request.user,
                is_completed=True,
            ).values_list("stop_number", flat=True)
        )

    return render(request, "home/my_athlos.html", {
        "stops": stops,
        "completed_stops": completed_stops,
    })

@login_required
@require_POST
def save_challenge_progress(request):
    try:
        stop_number = int(request.POST.get("stop", ""))
    except ValueError:
        return JsonResponse({"error": "Invalid challenge."}, status=400)

    if not 1 <= stop_number <= len(ATHLOS_CHALLENGES):
        return JsonResponse({"error": "Invalid challenge."}, status=400)

    action = request.POST.get("action")
    if action == "opened":
        changes = {"last_opened_at": timezone.now()}
    elif action in {"complete", "incomplete"}:
        changes = {"is_completed": action == "complete"}
    else:
        return JsonResponse({"error": "Invalid progress action."}, status=400)

    ChallengeProgress.objects.update_or_create(
        user=request.user,
        stop_number=stop_number,
        defaults=changes,
    )
    return JsonResponse({"saved": True})


@login_required
@require_POST
def ask_coach(request, stop_number):
    route_url = reverse("home:my_athlos")

    if not 1 <= stop_number <= len(ATHLOS_CHALLENGES):
        return redirect(route_url)

    return_url = f"{route_url}#athlos-guide-{stop_number}"
    body = request.POST.get("message", "").strip()
    video = request.FILES.get("video")

    if len(body) > 1000:
        messages.error(request, "Keep your message to 1,000 characters.")
        return redirect(return_url)

    if not body and not video:
        messages.error(request, "Write a message or attach a video.")
        return redirect(return_url)

    if video:
        if Path(video.name).suffix.lower() not in {".mp4", ".webm"}:
            messages.error(request, "Choose an MP4 or WebM video.")
            return redirect(return_url)

        if not 0 < video.size <= 25 * 1024 * 1024:
            messages.error(request, "Choose a video no larger than 25 MB.")
            return redirect(return_url)

    coach = get_user_model().objects.filter(
        username=settings.ATHLOS_COACH_USERNAME,
        is_active=True,
        groups__name="Coach",
    ).first()

    if coach is None:
        messages.error(request, "Your coach is unavailable right now.")
        return redirect(return_url)

    # Store video bytes and their question together so a partial upload leaves no message.
    with transaction.atomic():
        question = CoachQuestion.objects.create(
            member=request.user,
            coach=coach,
            challenge_title=ATHLOS_CHALLENGES[stop_number - 1][0],
            body=body,
            video=coach_video_path(None, video.name) if video else "",
        )
        if video:
            CoachProofVideo.objects.create(question=question, content=video.read())
    messages.success(request, "Message sent to your coach.")
    return redirect(return_url)

@login_required
def coach_question_video(request, question_id):
    question = get_object_or_404(CoachQuestion, pk=question_id)

    is_sender = question.member_id == request.user.pk
    is_assigned_coach = (
        question.coach_id == request.user.pk
        and request.user.groups.filter(name="Coach").exists()
    )

    if not (is_sender or is_assigned_coach):
        raise PermissionDenied

    if not question.video:
        raise Http404

    try:
        content = CoachProofVideo.objects.values_list("content", flat=True).get(question=question)
        video = BytesIO(content)
    except CoachProofVideo.DoesNotExist:
        # Keep serving older files for as long as they remain on disk.
        try:
            video = question.video.open("rb")
        except FileNotFoundError as error:
            raise Http404 from error

    extension = Path(question.video.name).suffix
    response = FileResponse(
        video,
        as_attachment=True,
        filename=f"athlos-proof-{question.pk}{extension}",
        content_type="application/octet-stream",
    )
    response["Cache-Control"] = "private, no-store"
    return response

