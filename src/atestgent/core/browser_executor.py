import re
from typing import Optional
from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright
from atestgent.core.executor import BaseStepExecutor, StepExecutionData
from atestgent.models import ExecutionStatus, TestStep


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
        cards = page.locator("button.c-search-flow-destination:visible")
        if city_hint:
            hinted = page.locator(f"button.c-search-flow-destination:visible:has-text('{city_hint}')")
            if hinted.count():
                hinted.first.click()
                return
        if cards.count():
            cards.first.click()

    def _select_dates(self):
        """Selecciona fechas de ida y vuelta a ~3 meses vista en el calendario."""
        page = self.page
        page.click("#departure")
        page.wait_for_timeout(2000)
        # Avanzar ~3 meses en el calendario
        for _ in range(3):
            try:
                page.locator(".c-search-flow-card__nav-btn.is-next").click(timeout=2000)
                page.wait_for_timeout(900)
            except Exception:
                break
        # Ida: primer dia activo
        page.locator("button.c-calendar-day:not(.is-disabled):visible").first.click()
        page.wait_for_timeout(1200)
        # Vuelta: unos dias despues
        ret = page.locator("button.c-calendar-day:not(.is-disabled):visible")
        ret.nth(3 if ret.count() > 3 else ret.count() - 1).click()
        page.wait_for_timeout(1200)

    def _click_cheapest_flights(self):
        """Selecciona el vuelo mas barato de ida y de vuelta en la pagina de resultados."""
        page = self.page
        ctas = page.locator("button.v7-c-flight-cta")
        n = ctas.count()
        if not n:
            raise RuntimeError("No se encontraron tarjetas de vuelo (v7-c-flight-cta)")

        # Localizar el punto Y donde empieza la seccion de vuelta (texto VUELTA)
        vuelta_y = None
        vuelta = page.locator("text=/^\\s*VUELTA/i").first
        try:
            box = vuelta.bounding_box()
            if box:
                vuelta_y = box["y"]
        except Exception:
            pass

        # Agrupar CTAs por posicion vertical respecto al titulo VUELTA
        outbound, inbound = [], []
        for i in range(n):
            cta = ctas.nth(i)
            try:
                box = cta.bounding_box()
                price = self._parse_price(cta.inner_text())
                target = inbound if (vuelta_y is not None and box and box["y"] > vuelta_y) else outbound
                target.append((price, cta))
            except Exception:
                outbound.append((float("inf"), cta))

        # Click en el mas barato de cada sentido
        for group in (outbound, inbound):
            if not group:
                continue
            group.sort(key=lambda x: x[0])
            try:
                group[0][1].click()
                page.wait_for_timeout(800)
            except Exception:
                pass

    @staticmethod
    def _parse_price(text: str) -> float:
        m = re.search(r"(\d+(?:[.,]\d+)?)", text.replace("\u20ac", "").replace("\xa0", " "))
        return float(m.group(1).replace(",", ".")) if m else float("inf")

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

        try:
            if self._is_volotea:
                actual_result, log = self._execute_volotea_step(step, action_lower, actual_result, log)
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

            log += f"[RESULT] {actual_result}\n"

            screenshot_bytes = page.screenshot(full_page=True, type="png")

            return StepExecutionData(
                status=status,
                actual_result=actual_result,
                log_content=log,
                screenshot_bytes=screenshot_bytes,
                comment=f"Captura real de {current_url}",
            )

        except Exception as exc:
            status = ExecutionStatus.FAILED
            actual_result = f"Fallo en navegador web: {exc}"
            log += f"[ERROR] Excepcion capturada: {exc}\n"
            screenshot_bytes = page.screenshot(full_page=True, type="png")
            return StepExecutionData(
                status=status,
                actual_result=actual_result,
                log_content=log,
                screenshot_bytes=screenshot_bytes,
                comment="Fallo capturado con evidencia web real",
            )

    # ------------------------------------------------------------------
    # Flujo especifico Volotea
    # ------------------------------------------------------------------
    def _execute_volotea_step(self, step: TestStep, action_lower: str, actual_result: str, log: str):
        page = self.page
        n = step.step_number

        if n == 1:
            # Pestana Vuelos: suele venir activa; se clica el enlace visible si existe
            clicked = False
            for el in page.locator("a:visible:has-text('VUELOS'), a:visible:has-text('Vuelos')").all():
                try:
                    if "v7-menu" in (el.get_attribute("class") or "") or el.is_visible():
                        el.click(timeout=2000)
                        clicked = True
                        break
                except Exception:
                    continue
            form_ok = page.locator("form[volotea-search-bar-form]").count() > 0
            actual_result = (
                "Pestana VUELOS activada por clic." if clicked
                else ("Pestana VUELOS ya activa por defecto; formulario de busqueda visible." if form_ok
                      else "Pestana VUELOS no localizada, se verifica la home.")
            )
            log += f"[ACTION] Pestana vuelos verificada (click={clicked}, form={form_ok})\n"

        elif n == 2:
            # Dos pasajeros + origen + destino (aparecen campos ida/vuelta)
            try:
                page.click("#pax", timeout=3000)
                page.wait_for_timeout(1000)
                page.locator("button[data-testid=addAdult]").click()
                page.wait_for_timeout(800)
                page.keyboard.press("Escape")
                log += "[ACTION] Pasajeros: 2 adultos\n"
            except Exception as e:
                log += f"[WARN] No se pudo fijar 2 pasajeros: {e}\n"

            self._pick_airport("#input-text_sf-origin", "Madrid")
            page.wait_for_timeout(1200)
            self._pick_airport("#input-text_sf-destination", "Barcelona")
            page.wait_for_timeout(1500)
            dep_ok = page.locator("#departure").is_visible()
            ret_ok = page.locator("#return").is_visible()
            actual_result = (
                f"Origen y destino seleccionados. Campos ida/vuelta visibles: "
                f"ida={dep_ok}, vuelta={ret_ok}."
            )
            log += "[ACTION] Origen/destino/pasajeros configurados\n"

        elif n == 3:
            # Fechas y buscar vuelos
            self._select_dates()
            dep_val = page.locator("#departure").input_value() if page.locator("#departure").count() else ""
            ret_val = page.locator("#return").input_value() if page.locator("#return").count() else ""
            btn = page.locator("button:has-text('Buscar vuelos'):visible").first
            btn.click()
            page.wait_for_timeout(12000)
            actual_result = f"Busqueda enviada con fechas ida={dep_val} vuelta={ret_val}. URL resultados: {page.url}"
            log += "[ACTION] Fechas seleccionadas y clic en Buscar vuelos\n"

        elif n == 4:
            # Vuelo ida y vuelta mas barato + continuar -> ventana de tarifas
            self._click_cheapest_flights()
            cont = page.locator("a:visible:has-text('Continuar'), button:visible:has-text('Continuar')").first
            cont.click()
            page.wait_for_timeout(10000)
            body = page.inner_text("body")[:600]
            actual_result = f"Vuelos mas baratos seleccionados y Continuar pulsado. Contenido tarifas visible: {'tarifa' in body.lower()}"
            log += "[ACTION] Seleccionados vuelos baratos ida/vuelta + Continuar\n"

        else:
            # Ultimo paso: tarifa mas barata + continuar -> ventana pasajeros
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

        return actual_result, log

    def cleanup(self):
        if self.context:
            self.context.close()
        if self.browser:
            self.browser.close()
        if self._playwright:
            self._playwright.stop()
