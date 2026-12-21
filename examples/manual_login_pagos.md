# MAN-001: Manual de Pruebas de Autenticacion y Pagos
Versión: 1.0

Manual de pruebas para validar el flujo crítico de inicio de sesión y pasarela de pago para clientes registrados.

## TC-AUTH-01: Inicio de sesion exitoso con credenciales validas

Validar que un usuario registrado pueda acceder a la plataforma correctamente.

**Precondiciones:**
- El usuario `testuser@example.com` existe en la base de datos.
- El servicio de autenticación está activo.

| Paso | Acción | Datos | Resultado Esperado |
| :--- | :----- | :---- | :----------------- |
| 1 | Acceder a la URL de login | url: /login | Formulario de inicio de sesión desplegado |
| 2 | Introducir correo electrónico y contraseña | user: testuser@example.com, pass: P@ssw0rd2026 | Campos rellenados correctamente |
| 3 | Hacer clic en el botón 'Iniciar Sesión' | N/A | Redirección al Dashboard principal y sesión iniciada |

## TC-PAY-02: Procesamiento de pago con tarjeta de credito

Verificar que el cobro se realice con éxito para pedidos con saldo suficiente.

**Precondiciones:**
- Usuario con sesión activa en la plataforma.
- Carrito con al menos un producto agregado.

| Paso | Acción | Datos | Resultado Esperado |
| :--- | :----- | :---- | :----------------- |
| 1 | Navegar a la pantalla de Checkout | url: /checkout | Resumen del pedido con importe visible |
| 2 | Seleccionar método de pago 'Tarjeta de Crédito' | metodo: TDC | Formulario para datos de tarjeta visible |
| 3 | Ingresar número de tarjeta, expiración y CVV | num: 4111222233334444, exp: 12/28, cvv: 123 | Campos formateados y validados |
| 4 | Pulsar botón 'Confirmar Pago' | N/A | Pantalla de confirmación con código de transacción |
