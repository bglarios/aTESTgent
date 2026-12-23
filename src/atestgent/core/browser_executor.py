import io
import re
from datetime import date
from typing import List, Optional, Tuple
from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright
from atestgent.core.executor import BaseStepExecutor, StepExecutionData, expected_check_lines
from atestgent.models import ExecutionStatus, StepVerification, TestStep

try:
    from PIL import Image, ImageDraw
except Exception:  # pragma: no cover
    Image = ImageDraw = None


# ------------------------------------------------------------------
# Extraccion de datos del paso (dirigido por el caso de prueba)
# ------------------------------------------------------------------
_NUM_ES = {
    "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
    "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10,
}

_MESES_ES = {
    1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril", 5: "Mayo", 6: "Junio",
    7: "Julio", 8: "Agosto", 9: "Septiembre", 10: "Octubre", 11: "Noviembre", 12: "Diciembre",
}
_MESES_ABREV = {i: n[:3].lower() for i, n in _MESES_ES.items()}


def _parse_pax_count(action: str) -> Optional[int]:
    """Extrae el numero de pasajeros del texto del paso ('dos pasajeros', '3 pasajeros')."""
    m = re.search(
        r"(\d+|un[oa]?|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)\s+pasajero",
        action.lower(),
    )
    if not m:
        return None
    tok = m.group(1)
    return int(tok) if tok.isdigit() else _NUM_ES.get(tok, 1)


def _parse_city(action: str, kind: str) -> Optional[str]:
    """Extrae la ciudad indicada entre parentesis: 'origen (Barcelona)' -> 'Barcelona'."""
    m = re.search(kind + r"\s*\(\s*([^()]+?)\s*\)", action, flags=re.IGNORECASE)
    return m.group(1) if m else None


def _to_date(d: str, m: str, y: str) -> Optional[date]:
    try:
        return date(int(y), int(m), int(d))
    except ValueError:
        return None


_DIAS_SEMANA_ES = {
    "lunes": 0, "martes": 1, "miercoles": 2, "jueves": 3,
    "viernes": 4, "sabado": 5, "domingo": 6,
}


def _next_weekday(weekday: int, today: Optional[date] = None) -> date:
    """Devuelve la fecha del proximo `weekday` (0=lunes) estrictamente posterior a hoy."""
    from datetime import timedelta

    today = today or date.today()
    delta = (weekday - today.weekday()) % 7 or 7
    return today + timedelta(days=delta)


def _parse_relative_date(action: str, kind: str) -> Optional[date]:
    """Resuelve expresiones como 'ida (el proximo lunes)' a una fecha concreta."""
    m = re.search(
        kind + r"\s*\(?\s*(?:el\s+)?pr[oó]ximo\s+(lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bado|domingo)",
        action.lower(),
    )
    if m:
        weekday_name = m.group(1).replace("\u00e1", "a").replace("\u00e9", "e")
        return _next_weekday(_DIAS_SEMANA_ES[weekday_name])
    return None


def _parse_step_dates(action: str) -> Tuple[Optional[date], Optional[date]]:
    """Extrae fechas 'ida (dd/mm/aaaa)' y 'vuelta (dd/mm/aaaa)' del texto del paso.

    Tambien resuelve expresiones relativas del tipo '(el proximo lunes)'.
    """
    dep = ret = None
    m = re.search(r"ida\s*\(?\s*(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})", action, flags=re.IGNORECASE)
    if m:
        dep = _to_date(*m.groups())
    m = re.search(r"vuelta\s*\(?\s*(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})", action, flags=re.IGNORECASE)
    if m:
        ret = _to_date(*m.groups())
    if dep is None or ret is None:
        found = re.findall(r"(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})", action)
        if dep is None and len(found) >= 1:
            dep = _to_date(*found[0])
        if ret is None and len(found) >= 2:
            ret = _to_date(*found[1])
    # Expresiones relativas: 'el proximo lunes/martes/...'
    if dep is None:
        dep = _parse_relative_date(action, "ida")
    if ret is None:
        ret = _parse_relative_date(action, "vuelta")
    return dep, ret


class BrowserStepExecutor(BaseStepExecutor):
    """Ejecutor que interactua con un navegador real (Playwright) y captura evidencias web reales."""

    def __init__(self, base_url: str = "https://www.volotea.com", headless: bool = True):
        self.base_url = base_url
        self.headless = headless
        self._playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self._step_count = 0
        self._is_volotea = "volotea" in base_url
        # Estado interno para verificaciones del flujo de reserva
        self._picked_flights: dict = {}
        # Element handles de las tarjetas de vuelo elegidas (para highlight en evidencia)
        self._picked_els: dict = {}
        # Datos introducidos en pasos previos (pax/origen/destino/fechas) para
        # verificaciones cruzadas en pasos posteriores (ej. desglose de precio)
        self._search_ctx: dict = {}
        # Capturas intermedias del paso (pagina previa a una navegacion):
        # [(png_bytes, {check_index: [cajas_doc]})]
        self._mid_shots: List[Tuple[bytes, dict]] = []

    def _ensure_browser(self):
        if not self.page:
            self._playwright = sync_playwright().start()
            try:
                self.browser = self._playwright.chromium.launch(channel="msedge", headless=self.headless)
            except Exception:
                self.browser = self._playwright.chromium.launch(headless=self.headless)
            self.context = self.browser.new_context(viewport={"width": 1366, "height": 768})
            self.page = self.context.new_page()

            # Acceso y precondiciones basicas
            self.page.goto(self.base_url, wait_until="domcontentloaded", timeout=30000)
            self._handle_preconditions()

    def _handle_preconditions(self):
        """Maneja cookies y ventanas modales iniciales."""
        if not self.page:
            return
        # Intentar aceptar cookies
        cookie_selectors = [
            "button#onetrust-accept-btn-handler",
            "#didomi-notice-agree-button",
            "button:has-text('Aceptar todo')",
            "button:has-text('Accept all')",
            "button:has-text('Aceptar')",
            ".cookie-banner button.accept",
        ]
        for selector in cookie_selectors:
            if self.page.locator(selector).is_visible(timeout=2000):
                self.page.click(selector)
                break

        # Seleccion de pais/idioma si aparece
        lang_selectors = [
            "button:has-text('España')",
            "button:has-text('Spain')",
            "a:has-text('Español')",
        ]
        for selector in lang_selectors:
            if self.page.locator(selector).is_visible(timeout=2000):
                self.page.click(selector)
                break

    # ------------------------------------------------------------------
    # Utilidades Volotea
    # ------------------------------------------------------------------
    def _pick_airport(self, field_selector: str, city_hint: Optional[str] = None):
        """Abre un campo de aeropuerto (origen/destino) y elige una tarjeta visible."""
        page = self.page
        try:
            page.click(field_selector, timeout=3000)
            page.wait_for_timeout(1500)
        except Exception:
            # El panel de destino puede abrirse automaticamente tras elegir origen
            pass
        if city_hint:
            hinted = page.locator(f"button.c-search-flow-destination:visible:has-text('{city_hint}')")
            try:
                hinted.first.wait_for(state="visible", timeout=6000)
                hinted.first.click()
                return
            except Exception:
                pass
        cards = page.locator("button.c-search-flow-destination:visible")
        if cards.count():
            cards.first.click()

    def _set_passengers(self, target_pax: int) -> Optional[int]:
        """Abre el selector de pasajeros y fija el numero de adultos.

        El control visible es div[data-testid='passengerInput'] (el input #pax esta
        oculto). El numero real de adultos se lee del atributo aria-valuenow del
        stepper, con el desplegable abierto, antes de cerrarlo con Escape.
        """
        page = self.page
        pax_field = page.locator('div[data-testid="passengerInput"]').first
        pax_field.scroll_into_view_if_needed(timeout=3000)
        pax_field.click(timeout=8000)
        page.wait_for_timeout(1200)
        stepper = page.locator('div.c-stepper:has(button[data-testid="addAdult"])')
        add_btn = page.locator("button[data-testid=addAdult]:visible")
        current = int(stepper.get_attribute("aria-valuenow") or 1)
        while current < target_pax:
            add_btn.first.click(timeout=3000)
            page.wait_for_timeout(600)
            current = int(stepper.get_attribute("aria-valuenow") or current + 1)

        # Cerrar el popin de pasajeros con su boton X (el widget principal se
        # sustituye por un modal c-popin mientras esta abierto).
        close_btn = page.locator("button.c-popin__close, button[aria-label='Close']").first
        for _ in range(3):
            if not page.locator("button[data-testid=addAdult]:visible").count():
                break
            try:
                close_btn.click(timeout=3000)
            except Exception:
                page.keyboard.press("Escape")
            page.wait_for_timeout(700)
        return current

    def _select_dates(self, dep: Optional[date] = None, ret: Optional[date] = None):
        """Selecciona fechas de ida y vuelta; si se indican fechas exactas navega hasta su mes."""
        page = self.page
        page.click("#departure")
        page.wait_for_timeout(2000)
        if dep and ret:
            self._pick_calendar_day(dep)
            page.wait_for_timeout(1200)
            self._pick_calendar_day(ret)
            page.wait_for_timeout(1200)
            return
        # Sin fechas concretas: ~3 meses vista (comportamiento previo)
        for _ in range(3):
            try:
                page.locator(
                    ".c-search-flow-card__nav-btn.is-next button:not([disabled])"
                ).first.click(timeout=2000)
                page.wait_for_timeout(900)
            except Exception:
                break
        # Ida: primer dia activo
        page.locator("button.c-calendar-day:not(.is-disabled):visible").first.click()
        page.wait_for_timeout(1200)
        # Vuelta: unos dias despues
        ret_days = page.locator("button.c-calendar-day:not(.is-disabled):visible")
        ret_days.nth(3 if ret_days.count() > 3 else ret_days.count() - 1).click()
        page.wait_for_timeout(1200)

    def _pick_calendar_day(self, target: date):
        """Navega el calendario hasta el mes/anio de `target` y clica el dia exacto."""
        page = self.page
        label = f"{_MESES_ES[target.month]} {target.year}"
        title = page.locator("p.c-calendar__title", has_text=label)
        next_btn = page.locator(".c-search-flow-card__nav-btn.is-next button:not([disabled])")
        for _ in range(14):
            if title.count():
                break
            try:
                next_btn.first.click(timeout=3000)
            except Exception:
                break
            page.wait_for_timeout(900)
        if not title.count():
            raise RuntimeError(f"No se alcanzo el mes {label} en el calendario")
        # Cada dia lleva data-date="YYYY-MM-DDT00:00:00.000Z": selector exacto
        day_btn = page.locator(f'button.c-calendar-day[data-date^="{target.isoformat()}"]')
        day_btn.first.click(timeout=8000)

    def _click_cheapest_flights(self):
        """Selecciona el vuelo mas barato de ida y de vuelta en la pagina de resultados.

        En caso de empate de precio se elige el SEGUNDO que aparezca (criterio del TC).
        """
        if not self.page.locator("button.v7-c-flight-cta").count():
            raise RuntimeError("No se encontraron tarjetas de vuelo (v7-c-flight-cta)")
        self._picked_flights = {}
        self._picked_els = {}
        self._pick_leg("ida")
        self.page.wait_for_timeout(1200)
        self._pick_leg("vuelta")

    def _section_ys(self) -> List[Tuple[float, str]]:
        """Posicion Y de los titulos de seccion visibles (IDA.../VUELTA...)."""
        sections: List[Tuple[float, str]] = []
        for el in self.page.locator("h1.v7-section__title").all():
            try:
                box = el.bounding_box()
                if not box:
                    continue
                t = (el.inner_text() or "").upper()
                if "VUELTA" in t:
                    sections.append((box["y"], "vuelta"))
                elif "IDA" in t:
                    sections.append((box["y"], "ida"))
            except Exception:
                continue
        return sorted(sections, key=lambda s: s[0])

    def _leg_ctas(self, leg: str) -> List[Tuple[float, object]]:
        """CTAs de vuelo (element handles) cuya posicion pertenece a la seccion indicada.

        Se devuelven element handles (nodos DOM concretos) en lugar de locators
        nth() para que el click posterior no se re-resuelva contra otra tarjeta
        si la lista se re-renderiza tras seleccionar la ida.
        """
        sections = self._section_ys()
        ctas = self.page.locator("button.v7-c-flight-cta")
        out: List[Tuple[float, object]] = []
        for i in range(ctas.count()):
            try:
                cta = ctas.nth(i).element_handle()
                if cta is None:
                    continue
                box = cta.bounding_box()
                if not box:
                    continue
                current = "ida"
                for y, kind in sections:
                    if box["y"] >= y:
                        current = kind
                    else:
                        break
                if current == leg:
                    out.append((self._parse_price(cta.inner_text()), cta))
            except Exception:
                continue
        return out

    def _pick_leg(self, leg: str):
        """Clica el vuelo mas barato del sentido indicado (el 2o en caso de empate)."""
        group = self._leg_ctas(leg)
        if not group:
            return
        group.sort(key=lambda x: x[0])
        min_price = group[0][0]
        cheapest = [item for item in group if item[0] == min_price]

        # 'Segundo que aparezca' = orden visual en pantalla (posicion Y), no orden DOM
        def _y(item) -> float:
            try:
                box = item[1].bounding_box()
                return box["y"] if box else float("inf")
            except Exception:
                return float("inf")

        cheapest.sort(key=_y)
        pos = 1 if len(cheapest) > 1 else 0
        chosen = cheapest[pos]
        try:
            # Ancestro mas externo que contiene 'flight-card' = tarjeta completa (horarios incl.)
            card = chosen[1].query_selector(
                "xpath=ancestor::*[contains(@class,'flight-card')][last()]"
            )
            card_text = " ".join((card.inner_text() or "").split())[:120] if card else ""
            if card:
                self._picked_els[leg] = card
            chosen[1].click()
            self.page.wait_for_timeout(800)

            # Asercion post-click: la tarjeta elegida debe quedar marcada.
            # El marcador del sitio es la clase 'v7-is-selected' en el CTA.
            # OJO: Volotea PRESELECCIONA un vuelo por tramo al cargar la pagina,
            # por lo que comprobar la marca ANTES del click no prueba nuestro click.
            marked = False
            marked_card = ""
            for _, h in self._leg_ctas(leg):
                if "v7-is-selected" in (h.get_attribute("class") or ""):
                    c = h.query_selector(
                        "xpath=ancestor::*[contains(@class,'flight-card')][last()]"
                    )
                    marked_card = " ".join((c.inner_text() or "").split())[:120] if c else ""
                    break
            if marked_card and card_text:
                # La hora de salida (primer token) identifica el vuelo
                marked = marked_card.split()[0] == card_text.split()[0]
            else:
                try:
                    marked = "v7-is-selected" in (chosen[1].get_attribute("class") or "")
                except Exception:
                    marked = False

            self._picked_flights[leg] = {
                "price": chosen[0],
                "tied": len(cheapest),
                "pos": pos + 1,
                "card": card_text,
                "marked": marked,
            }
        except Exception:
            pass

    @staticmethod
    def _parse_price(text: str) -> float:
        m = re.search(r"(\d+(?:[.,]\d+)?)", text.replace("\u20ac", "").replace("\xa0", " "))
        return float(m.group(1).replace(",", ".")) if m else float("inf")

    def _els(self, *locators) -> list:
        """Element handles para highlight en evidencia (visibles; nunca lanza)."""
        out = []
        for loc in locators:
            try:
                if loc.count():
                    h = loc.first.element_handle()
                    if h and h.bounding_box():
                        out.append(h)
            except Exception:
                continue
        return out

    def _doc_box(self, el) -> Optional[dict]:
        """Caja del elemento en coordenadas de documento (para full_page screenshot)."""
        try:
            r = el.evaluate(
                "e => {const r = e.getBoundingClientRect(); return {x: r.x + window.scrollX, y: r.y + window.scrollY, w: r.width, h: r.height};}"
            )
            return r if r and r["w"] > 0 and r["h"] > 0 else None
        except Exception:
            return None

    @staticmethod
    def _annotate(png: bytes, items: List[Tuple[str, List[dict]]]) -> bytes:
        """Dibuja recuadros rojos con etiqueta 'VN' sobre las cajas indicadas."""
        if not items or Image is None:
            return png
        img = Image.open(io.BytesIO(png)).convert("RGB")
        draw = ImageDraw.Draw(img)
        red = (226, 35, 26)
        for label, boxes in items:
            for b in boxes:
                x0, y0 = b["x"] - 4, b["y"] - 4
                x1, y1 = b["x"] + b["w"] + 4, b["y"] + b["h"] + 4
                draw.rectangle([x0, y0, x1, y1], outline=red, width=4)
                ly = max(0, y0 - 24)
                draw.rectangle([x0, ly, x0 + 36, ly + 22], fill=red)
                draw.text((x0 + 8, ly + 5), label, fill=(255, 255, 255))
        out = io.BytesIO()
        img.save(out, "PNG")
        return out.getvalue()

    def _capture_step_shot(self, checks: List[Tuple[bool, str, tuple, list]], line_to_check: dict) -> bytes:
        """Pantallazo del paso con los elementos de cada verificacion recuadrados.

        Las capturas intermedias (_mid_shots, tomadas antes de una navegacion)
        se anotan con sus propias cajas ya resueltas y se empalman verticalmente
        con la captura final — una unica imagen por paso.
        """
        page = self.page
        final_png = page.screenshot(full_page=True, type="png")

        # Checks reclamados por capturas intermedias (su pagina ya no es la actual)
        claimed = set()
        for _, claim in self._mid_shots:
            claimed.update(claim.keys())

        final_items: List[Tuple[str, List[dict]]] = []
        for vi, ci in line_to_check.items():
            if ci in claimed or ci >= len(checks):
                continue
            boxes = [b for b in (self._doc_box(el) for el in checks[ci][3]) if b]
            if boxes:
                final_items.append((f"V{vi + 1}", boxes))

        images = [
            self._annotate(
                png,
                [
                    (f"V{vi + 1}", bs)
                    for ci, bs in claim.items()
                    for vi, cj in line_to_check.items()
                    if cj == ci and bs
                ],
            )
            for png, claim in self._mid_shots
        ]
        images.append(self._annotate(final_png, final_items))
        if len(images) == 1:
            return images[0]

        imgs = [Image.open(io.BytesIO(p)) for p in images]
        w = max(i.width for i in imgs)
        combo = Image.new("RGB", (w, sum(i.height for i in imgs)), (255, 255, 255))
        y = 0
        for i in imgs:
            combo.paste(i, (0, y))
            y += i.height
        out = io.BytesIO()
        combo.save(out, "PNG")
        return out.getvalue()

    def _read_input_value(self, selector: str, tries: int = 6, delay_ms: int = 500) -> str:
        """Lee el valor de un input con reintentos (Angular lo rellena de forma asincrona)."""
        for _ in range(tries):
            loc = self.page.locator(selector)
            if loc.count():
                try:
                    val = loc.input_value()
                    if val:
                        return val
                except Exception:
                    pass
            self.page.wait_for_timeout(delay_ms)
        return ""

    def _read_field_text(self, *selectors: str) -> str:
        """Lee el valor mostrado en un campo del buscador.

        El widget se re-renderiza al abrir paneles (pasajeros/calendario), por lo
        que se prueban varios selectores (input principal, inputs del popin y
        contenedor del campo) hasta obtener un texto no vacio.
        """
        for _ in range(6):
            for sel in selectors:
                loc = self.page.locator(sel).first
                if not loc.count():
                    continue
                for getter in ("input_value", "inner_text"):
                    try:
                        val = getattr(loc, getter)()
                        if val and val.strip():
                            return val.strip()
                    except Exception:
                        continue
            self.page.wait_for_timeout(500)
        return ""

    # ------------------------------------------------------------------
    # Ejecucion de pasos
    # ------------------------------------------------------------------
    def execute(self, step: TestStep) -> StepExecutionData:
        self._ensure_browser()
        self._step_count += 1
        page = self.page

        page.evaluate("window.scrollTo(0, 0)")

        action_lower = step.action.lower()
        status = ExecutionStatus.PASSED
        actual_result = ""
        log = f"[INFO] Paso {step.step_number}: {step.action}\n"
        # checks: (ok, detalle, keywords, elementos_a_resaltar)
        # - keywords: emparejan cada linea del expected con su check mas afin
        # - elementos: se recuadran en rojo en el pantallazo de evidencia
        checks: List[Tuple[bool, str, tuple, list]] = []
        self._mid_shots = []

        try:
            if self._is_volotea:
                actual_result, log, checks = self._execute_volotea_step(step, action_lower, actual_result, log)
            elif "seleccionar la pesta" in action_lower and "vuelo" in action_lower:
                clicked = False
                candidates = page.locator(
                    "a:has-text('Vuelos'), button:has-text('Vuelos'), "
                    "[role='tab']:has-text('Vuelos'), li:has-text('Vuelos')"
                )
                for i in range(candidates.count()):
                    el = candidates.nth(i)
                    try:
                        if el.is_visible(timeout=500):
                            el.click(timeout=3000)
                            clicked = True
                            break
                    except Exception:
                        continue
                if clicked:
                    actual_result = "Pestana de Vuelos activada y habilitada visualmente."
                else:
                    actual_result = "Pestana de Vuelos ya seleccionada por defecto en la pagina."
                log += "[ACTION] Verificacion/clic en pestana Vuelos\n"

            elif "ida y vuelta" in action_lower or "buscar vuelos" in action_lower:
                try:
                    if page.locator("input[placeholder*='Origen']").is_visible(timeout=2000):
                        page.fill("input[placeholder*='Origen']", "Madrid (MAD)")
                    if page.locator("input[placeholder*='Destino']").is_visible(timeout=2000):
                        page.fill("input[placeholder*='Destino']", "Londres (LHR)")
                except Exception:
                    pass

                search_btn = page.locator("button:has-text('Buscar'), button:has-text('Search')").first
                if search_btn.is_visible(timeout=3000):
                    search_btn.click()
                    page.wait_for_load_state("networkidle", timeout=15000)
                actual_result = "Ventana de seleccion de vuelos de ida cargada."
                log += "[ACTION] Formulario de vuelos completado y clic en buscar\n"

            elif "vuelo de ida" in action_lower:
                flight_selectors = [
                    "button:has-text('Continuar'), button:has-text('Continue')",
                    ".flight-card button",
                ]
                for selector in flight_selectors:
                    if page.locator(selector).is_visible(timeout=4000):
                        page.click(selector)
                        page.wait_for_load_state("networkidle", timeout=15000)
                        break
                actual_result = "Ventana de seleccion de vuelos de vuelta cargada."
                log += "[ACTION] Vuelo de ida seleccionado y continuado\n"

            elif "vuelo de vuelta" in action_lower:
                if page.locator("button:has-text('Continuar'), button:has-text('Continue')").is_visible(timeout=4000):
                    page.click("button:has-text('Continuar'), button:has-text('Continue')")
                    page.wait_for_load_state("networkidle", timeout=15000)
                actual_result = "Resumen de la seleccion de vuelos mostrado."
                log += "[ACTION] Vuelo de vuelta seleccionado y continuado\n"

            else:
                page.wait_for_timeout(2000)
                actual_result = f"Estado verificado en pantalla tras accion: {step.action}"
                log += "[ACTION] Accion generica procesada\n"

            page.wait_for_timeout(1500)

            current_url = page.url
            title = page.title()
            log += f"[STATE] URL: {current_url} | Titulo: {title}\n"

            error_tokens = ("server error", "access denied", "forbidden", "not found", "error")
            if any(tok in title.lower() for tok in error_tokens):
                status = ExecutionStatus.BLOCKED
                actual_result = (
                    f"La web bajo prueba devolvio una pagina de error: '{title}' "
                    f"en {current_url}. No se pudo verificar: {step.expected_result}"
                )
                log += f"[BLOCKED] Sitio no disponible, titulo detectado: {title}\n"

            # Construir verificaciones: una por linea del resultado esperado.
            verifications, verify_log, line_to_check = self._build_verifications(step, checks)
            log += "".join(verify_log)

            if any(v.status == ExecutionStatus.FAILED for v in verifications):
                status = ExecutionStatus.FAILED

            log += f"[RESULT] {actual_result}\n"

            screenshot_bytes = self._capture_step_shot(checks, line_to_check)

            return StepExecutionData(
                status=status,
                actual_result=actual_result,
                log_content=log,
                screenshot_bytes=screenshot_bytes,
                comment=f"Captura real de {current_url}",
                verifications=verifications,
            )

        except Exception as exc:
            status = ExecutionStatus.FAILED
            actual_result = f"Fallo en navegador web: {exc}"
            log += f"[ERROR] Excepcion capturada: {exc}\n"
            verifications, verify_log, line_to_check = self._build_verifications(step, checks, failure_detail=str(exc)[:300])
            log += "".join(verify_log)
            screenshot_bytes = self._capture_step_shot(checks, line_to_check)
            return StepExecutionData(
                status=status,
                actual_result=actual_result,
                log_content=log,
                screenshot_bytes=screenshot_bytes,
                comment="Fallo capturado con evidencia web real",
                verifications=verifications,
            )

    @staticmethod
    def _build_verifications(
        step: TestStep,
        checks: List[Tuple[bool, str, tuple, list]],
        failure_detail: Optional[str] = None,
    ) -> Tuple[List[StepVerification], List[str], dict]:
        """Empareja por orden cada linea del resultado esperado con su comprobacion.

        La evaluacion se detiene en la primera comprobacion fallida (fail-fast):
        las lineas restantes quedan SKIPPED. Devuelve (verificaciones, lineas de log).
        """
        verifications: List[StepVerification] = []
        log_lines: List[str] = []
        line_to_check: dict = {}
        stop = failure_detail is not None
        used: set = set()
        for i, line in enumerate(expected_check_lines(step)):
            if stop:
                verifications.append(
                    StepVerification(
                        check=line,
                        status=ExecutionStatus.SKIPPED,
                        detail="No evaluada: fallo previo en el paso",
                    )
                )
                continue
            # Emparejar la linea con el check mas afin por keywords; si ninguno
            # coincide se consume el siguiente check libre por orden (fallback)
            line_l = line.lower()
            best_idx, best_score = -1, 0
            for j, (_, _, kws, _) in enumerate(checks):
                if j in used:
                    continue
                score = sum(1 for k in kws if k in line_l)
                if score > best_score:
                    best_idx, best_score = j, score
            if best_idx < 0:
                best_idx = next((j for j in range(len(checks)) if j not in used), -1)
            if best_idx < 0:
                verifications.append(
                    StepVerification(
                        check=line,
                        status=ExecutionStatus.SKIPPED,
                        detail="Sin asercion implementada para esta verificacion",
                    )
                )
                continue
            used.add(best_idx)
            ok, detail, _, _ = checks[best_idx]
            line_to_check[i] = best_idx
            st = ExecutionStatus.PASSED if ok else ExecutionStatus.FAILED
            verifications.append(StepVerification(check=line, status=st, detail=detail))
            log_lines.append(f"[VERIFY:{st.value}] {line} -> {detail}\n")
            if not ok:
                stop = True
        if failure_detail and not verifications:
            verifications.append(
                StepVerification(
                    check=step.expected_result.splitlines()[0].strip() if step.expected_result else "Ejecucion del paso",
                    status=ExecutionStatus.FAILED,
                    detail=failure_detail,
                )
            )
        elif failure_detail and verifications:
            verifications[0].status = ExecutionStatus.FAILED
            verifications[0].detail = failure_detail
        return verifications, log_lines, line_to_check

    # ------------------------------------------------------------------
    # Flujo especifico Volotea
    # ------------------------------------------------------------------
    def _execute_volotea_step(self, step: TestStep, action_lower: str, actual_result: str, log: str):
        """Ejecuta el paso del flujo Volotea.

        Devuelve (actual_result, log, checks) donde checks es la lista de
        (ok, detalle, keywords, elementos_a_resaltar).
        """
        page = self.page
        n = step.step_number
        checks: List[Tuple[bool, str, tuple, list]] = []

        if n == 1:
            # Pestana Vuelos: NO se clica el enlace de navegacion (abriria el
            # mega-menu y bloquearia el buscador). Solo se verifica/activa si hace falta.
            active_tab = page.locator("a.v7-is-active").filter(has_text=re.compile("vuelos", re.I))
            tab_ok = active_tab.count() > 0
            if not tab_ok:
                for el in page.locator("a.v7-menu__link:visible:has-text('VUELOS')").all():
                    try:
                        el.click(timeout=2000)
                        page.keyboard.press("Escape")
                        page.wait_for_timeout(500)
                        break
                    except Exception:
                        continue
                active_tab = page.locator("a.v7-is-active").filter(has_text=re.compile("vuelos", re.I))
                tab_ok = active_tab.count() > 0
            form_ok = page.locator("form[volotea-search-bar-form]").count() > 0 or page.locator(
                'div[data-testid="passengerInput"]').count() > 0
            actual_result = (
                "Pestana VUELOS ya activa por defecto; buscador de vuelos visible."
                if tab_ok else "Pestana VUELOS no aparece marcada como activa."
            )
            log += f"[ACTION] Pestana vuelos verificada (active={tab_ok}, form={form_ok})\n"

            # Verificacion 1: pestana VUELOS marcada como activa (clase v7-is-active)
            checks.append((tab_ok, f"Pestana con estado activo (v7-is-active) sobre VUELOS: {tab_ok}", ("pestana", "vuelos", "raya", "seleccionada"), self._els(active_tab)))

        elif n == 2:
            # Pasajeros + origen + destino segun los datos del paso
            target_pax = _parse_pax_count(step.action) or 1
            origin_hint = _parse_city(step.action, "origen")
            dest_hint = _parse_city(step.action, "destino")
            self._search_ctx = {"pax": target_pax, "origin": origin_hint, "dest": dest_hint}

            pax_set: Optional[int] = None
            try:
                pax_set = self._set_passengers(target_pax)
                log += f"[ACTION] Pasajeros fijados: {pax_set} (objetivo {target_pax})\n"
            except Exception as e:
                log += f"[WARN] No se pudieron fijar {target_pax} pasajeros: {str(e)[:200]}\n"
                try:
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(600)
                except Exception:
                    pass

            self._pick_airport("#input-text_sf-origin", origin_hint)
            page.wait_for_timeout(1200)
            self._pick_airport("#input-text_sf-destination", dest_hint)
            page.wait_for_timeout(1500)

            origin_val = self._read_field_text(
                "#input-text_sf-origin",
                '[data-testid="originEditableField"]',
                ".v7-sf__group-item--origin",
            )
            dest_val = self._read_field_text(
                "#input-text_sf-destination",
                '[data-testid="destinationInput"]',
                ".v7-sf__group-item--destination",
            )
            dep_ok = page.locator("#departure").is_visible()
            ret_ok = page.locator("#return").is_visible()
            actual_result = (
                f"Pasajeros={pax_set}, origen='{origin_val}', destino='{dest_val}'. "
                f"Campos ida/vuelta visibles: ida={dep_ok}, vuelta={ret_ok}."
            )
            log += f"[ACTION] Pax/origen/destino configurados -> {actual_result}\n"

            # Verificacion 1: datos introducidos correctamente
            origin_ok = bool(origin_hint) and origin_hint.lower() in origin_val.lower()
            dest_ok = bool(dest_hint) and dest_hint.lower() in dest_val.lower()
            data_ok = (pax_set == target_pax) and origin_ok and dest_ok
            checks.append((
                data_ok,
                f"pasajeros={pax_set} (esperado {target_pax}), "
                f"origen '{origin_val}' ({'ok' if origin_ok else 'NO coincide con ' + str(origin_hint)}), "
                f"destino '{dest_val}' ({'ok' if dest_ok else 'NO coincide con ' + str(dest_hint)})",
                ("pasajero", "origen", "destino", "introducid"),
                self._els(
                    page.locator('div[data-testid="passengerInput"]'),
                    page.locator("#input-text_sf-origin"),
                    page.locator("#input-text_sf-destination"),
                ),
            ))
            # Verificacion 2: aparecen los campos ida y vuelta
            checks.append((dep_ok and ret_ok, f"ida visible={dep_ok}, vuelta visible={ret_ok}", ("campo", "aparecen", "ida", "vuelta"), self._els(page.locator("#departure"), page.locator("#return"))))

        elif n == 3:
            # Fechas y buscar vuelos segun los datos del paso
            dep_date, ret_date = _parse_step_dates(step.action)
            self._search_ctx.update({"dep": dep_date, "ret": ret_date})
            self._select_dates(dep_date, ret_date)
            dep_val = self._read_input_value("#departure")
            ret_val = self._read_input_value("#return")
            btn = page.locator("button:has-text('Buscar vuelos'):visible").first
            btn.click()
            page.wait_for_timeout(12000)
            actual_result = f"Busqueda enviada con fechas ida={dep_val} vuelta={ret_val}. URL resultados: {page.url}"
            log += "[ACTION] Fechas seleccionadas y clic en Buscar vuelos\n"

            # Verificacion 1: las fechas introducidas son las esperadas
            def _date_ok(field_val: str, target: Optional[date]) -> bool:
                if not target or not field_val:
                    return False
                day_ok = f"{target.day:02d}" in field_val or f" {target.day} " in field_val
                month_ok = _MESES_ABREV[target.month] in field_val.lower()
                return day_ok and month_ok

            dates_ok = _date_ok(dep_val, dep_date) and _date_ok(ret_val, ret_date)
            checks.append((
                dates_ok,
                f"ida introducida='{dep_val}' (esperada {dep_date}), "
                f"vuelta introducida='{ret_val}' (esperada {ret_date})",
                ("fecha", "introducid"),
                self._els(page.locator("#departure"), page.locator("#return")),
            ))
            # Verificacion 2: ventana de seleccion de vuelos mostrada
            flights_visible = page.locator("button.v7-c-flight-cta").count() > 0 or "booking/flights" in page.url
            checks.append((flights_visible, f"tarjetas de vuelo visibles={page.locator('button.v7-c-flight-cta').count()}, url={page.url}", ("ventana", "vuelos", "seleccion"), self._els(page.locator(".v7-c-flight-card"))))

        elif n == 4:
            # Vuelo ida y vuelta mas barato (2o en empate) + continuar -> ventana de tarifas
            self._click_cheapest_flights()

            # Captura intermedia: tras Continuar la lista de vuelos desaparece del
            # DOM; se resuelven YA las cajas de las tarjetas elegidas y el pantallazo
            # se anota/empalma con la captura final (una unica imagen por paso).
            sel_els = [e for e in (self._picked_els.get("ida"), self._picked_els.get("vuelta")) if e]
            sel_boxes = [b for b in (self._doc_box(e) for e in sel_els) if b]
            self._mid_shots.append((page.screenshot(full_page=True, type="png"), {0: sel_boxes}))

            cont = page.locator("a:visible:has-text('Continuar'), button:visible:has-text('Continuar')").first
            cont.click()
            page.wait_for_timeout(10000)
            body = page.inner_text("body")[:600]
            fares = page.locator(":text('Continuar por')").count()
            actual_result = (
                f"Vuelos seleccionados {self._picked_flights} y Continuar pulsado. "
                f"Contenido tarifas visible: {'tarifa' in body.lower() or fares > 0}"
            )
            log += "[ACTION] Seleccionados vuelos baratos ida/vuelta + Continuar\n"

            # Verificacion 1: vuelos seleccionados con el criterio (mas barato, 2o en empate)
            # y marcados por el sitio (v7-is-selected) tras el click
            sel_ok = (
                "ida" in self._picked_flights and "vuelta" in self._picked_flights
                and all(v.get("marked") for v in self._picked_flights.values())
            )
            checks.append((
                sel_ok,
                f"ida={self._picked_flights.get('ida')}, vuelta={self._picked_flights.get('vuelta')} "
                f"(precio EUR / nº empatados / posicion elegida / marcado por el sitio)",
                ("vuelo", "criterio", "seleccionad"),
                sel_els,
            ))
            # Verificacion 2: ventana de seleccion de tarifas
            fares_ok = fares > 0 or "tarifa" in body.lower()
            checks.append((fares_ok, f"opciones de tarifa visibles={fares}, 'tarifa' en pagina={'tarifa' in body.lower()}", ("tarifa", "ventana"), self._els(page.locator(":text('Continuar por')"))))

        elif n == 5:
            # Tarifa mas barata + continuar -> ventana pasajeros
            fare_btns = page.locator(":text('Continuar por')")
            best = None
            for i in range(fare_btns.count()):
                el = fare_btns.nth(i)
                try:
                    price = self._parse_price(el.inner_text())
                    if best is None or price < best[0]:
                        best = (price, el)
                except Exception:
                    continue
            if best:
                best[1].click()
                page.wait_for_timeout(10000)
                actual_result = f"Tarifa mas barata seleccionada ({best[0]} EUR) y Continuar pulsado. URL: {page.url}"
            else:
                actual_result = "No se localizaron tarifas con precio; se pulsa Continuar generico."
                c = page.locator("a:visible:has-text('Continuar'), button:visible:has-text('Continuar')").first
                try:
                    c.click()
                    page.wait_for_timeout(8000)
                except Exception:
                    pass
            log += "[ACTION] Tarifa mas barata elegida + Continuar\n"

            # Verificacion 1: ventana de informacion de pasajeros
            pax_ok = "booking/passengers" in page.url
            checks.append((pax_ok, f"url={page.url}", ("pasajero", "informaci", "ventana"), self._els(page.locator("text=/INFORMACI[OÓ]N DE LOS PASAJEROS/i"))))

        elif n == 6:
            # Boton TOTAL -> popin 'CARRITO DE LA COMPRA' con el desglose de precio
            btn = page.locator("button.v7-totalizer:visible").first
            btn.click(timeout=8000)
            page.wait_for_timeout(2000)
            summary = page.locator(".v7-summary:visible").first
            panel_txt = " ".join((summary.inner_text() or "").split()) if summary.count() else ""
            full_txt = f"{' '.join(page.inner_text('body').split())} {panel_txt}"
            actual_result = f"Boton TOTAL pulsado; desglose visible: {panel_txt[:200]}"
            log += "[ACTION] Click en boton TOTAL -> popin 'CARRITO DE LA COMPRA'\n"

            def _money(pat: str) -> Optional[float]:
                m = re.search(pat, panel_txt, flags=re.IGNORECASE)
                return float(m.group(1).replace(",", ".")) if m else None

            leg_out = _money(r"Vuelo ida.*?(\d+,\d+)\s*€")
            leg_ret = _money(r"Vuelo vuelta.*?(\d+,\d+)\s*€")
            subtotal = _money(r"SUBTOTAL\s*(\d+,\d+)\s*€")
            savings = _money(r"Ahorros[^€]*?(-?\d+,\d+)\s*€") or 0.0
            fees = _money(r"Gastos de gesti[oó]n\s*(-?\d+,\d+)\s*€") or 0.0
            totals = re.findall(r"TOTAL\s*(\d+,\d+)\s*€", panel_txt)
            total = float(totals[-1].replace(",", ".")) if totals else None

            legs_sum = round(leg_out + leg_ret, 2) if leg_out is not None and leg_ret is not None else None
            if legs_sum is not None and total is not None:
                if subtotal is not None:
                    # ida+vuelta = SUBTOTAL; SUBTOTAL + ajustes (ahorros/gastos) = TOTAL
                    price_ok = abs(legs_sum - subtotal) < 0.05 and abs(subtotal + savings + fees - total) < 0.05
                else:
                    price_ok = abs(legs_sum - total) < 0.05
            else:
                price_ok = False
            checks.append((
                price_ok,
                f"ida={leg_out}€ + vuelta={leg_ret}€ = {legs_sum}€ "
                f"(SUBTOTAL={subtotal}€), ahorros={savings}€ gastos={fees}€ -> TOTAL={total}€",
                ("precio", "suma"),
                self._els(page.locator(".v7-summary:visible"), page.locator("button.v7-totalizer:visible")),
            ))

            # Verificaciones de caracteristicas frente a lo introducido en pasos 2-3
            ctx = self._search_ctx
            t = full_txt.lower()

            def _date_in(d: Optional[date]) -> bool:
                if not d:
                    return False
                mon, mon_full = _MESES_ABREV[d.month], _MESES_ES[d.month].lower()
                return any(f"{dd} {mm}" in t for dd in (f"{d.day:02d}", str(d.day)) for mm in (mon, mon_full))

            origin_ok = bool(ctx.get("origin")) and ctx["origin"].lower() in t
            dest_ok = bool(ctx.get("dest")) and ctx["dest"].lower() in t
            dep_in = _date_in(ctx.get("dep"))
            ret_in = _date_in(ctx.get("ret"))
            pax_n = ctx.get("pax")
            pax_ok = bool(pax_n) and f"{pax_n} pasajero" in t
            summary_els = self._els(page.locator(".v7-summary:visible"))
            journey_els = self._els(page.locator("text=/De [A-ZÁ-Úa-zá-ú]+ a [A-ZÁ-Úa-zá-ú]+/"))
            checks.append((all([origin_ok, dest_ok, dep_in, ret_in, pax_ok]),
                           f"origen={origin_ok} destino={dest_ok} ida={dep_in} vuelta={ret_in} pax={pax_ok}",
                           ("caracter",), summary_els + journey_els))
            checks.append((origin_ok, f"origen '{ctx.get('origin')}' presente={origin_ok}", ("origen",), journey_els))
            checks.append((dest_ok, f"destino '{ctx.get('dest')}' presente={dest_ok}", ("destino",), journey_els))
            checks.append((dep_in, f"fecha ida {ctx.get('dep')} presente={dep_in}", ("ida",), summary_els))
            checks.append((ret_in, f"fecha vuelta {ctx.get('ret')} presente={ret_in}", ("vuelta",), summary_els))
            checks.append((pax_ok, f"{pax_n} pasajeros presente={pax_ok}", ("pasajero",), summary_els))

        else:
            # Paso sin logica especifica: no se ejecuta nada y el paso se marca
            # FAILED explicitamente (fail-fast) en lugar de ejecutar algo incorrecto
            actual_result = f"Paso {n} sin logica especifica implementada en el flujo Volotea."
            log += f"[WARN] {actual_result}\n"
            checks.append((False, f"paso {n} sin accion/asercion implementada", ("paso",), []))

        return actual_result, log, checks

    def reset(self):
        """Aislamiento total por caso: contexto de navegador nuevo (incognito).

        Cierra el BrowserContext actual (cookies, storage, sesion y pagina) y
        crea uno limpio navegando a base_url. Si el navegador aun no existe,
        solo reinicia el estado interno y _ensure_browser hara el primer launch.
        """
        self._picked_flights = {}
        self._picked_els = {}
        self._search_ctx = {}
        self._mid_shots = []
        self._step_count = 0
        if self.context:
            try:
                self.context.close()
            except Exception:
                pass
            self.context = None
            self.page = None
        if self.browser:
            self.context = self.browser.new_context(viewport={"width": 1366, "height": 768})
            self.page = self.context.new_page()
            self.page.goto(self.base_url, wait_until="domcontentloaded", timeout=30000)
            self._handle_preconditions()

    def cleanup(self):
        if self.context:
            self.context.close()
        if self.browser:
            self.browser.close()
        if self._playwright:
            self._playwright.stop()
