--
-- PostgreSQL database dump
--

\restrict 7npj2yni81vnUoVq0dlpdAv27vcQwl5YSArg6ogIz0Yp3gxrmQP0uDp7niF1jRd

-- Dumped from database version 18.6
-- Dumped by pg_dump version 18.6

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Data for Name: auth_user; Type: TABLE DATA; Schema: public; Owner: vlad
--

INSERT INTO public.auth_user (id, password, last_login, is_superuser, username, first_name, last_name, email, is_staff, is_active, date_joined) VALUES (1, 'pbkdf2_sha256$1500000$TEDz7j7bxGabmD8sCzqrzO$sPCCCP2vFNyMVvc5Q6ZDGBEG3356Rszp5gUPQbRi5XA=', NULL, true, 'vlad', '', '', '', true, true, '2026-11-24 13:59:28.625384+02');


--
-- Name: auth_user_id_seq; Type: SEQUENCE SET; Schema: public; Owner: vlad
--

SELECT pg_catalog.setval('public.auth_user_id_seq', 1, true);


--
-- PostgreSQL database dump complete
--

\unrestrict 7npj2yni81vnUoVq0dlpdAv27vcQwl5YSArg6ogIz0Yp3gxrmQP0uDp7niF1jRd

