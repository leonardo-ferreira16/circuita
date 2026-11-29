import sys
from datetime import datetime, timezone
from sqlmodel import Session, select

from app.db.session import engine, create_db_and_tables
from app.models.user import User
from app.models.equipment import Equipment
from app.models.equipment_request import EquipmentRequest
from app.models.enums import (
    UserRole,
    UserArea,
    EquipmentType,
    EquipmentLocation,
    EquipmentRequestStatus,
)
from app.models.audit_log import AuditLog
from app.api.equipment_requests import (
    create_equipment_requests,
    validate_equipment_request,
    withdraw_equipment_request,
    cancel_own_equipment_request,
    get_equipment_request_audit_trail,
)
from app.schemas.equipment_request import (
    EquipmentRequestCreate,
    EquipmentRequestValidate,
)


def run_tests():
    print("Iniciando testes de transições e trilha de auditoria (RF06, RF07, RF10)...")
    create_db_and_tables()

    with Session(engine) as session:
        # 1. Recuperar usuários de teste
        operador = session.exec(select(User).where(User.employee_id == "OPE004")).first()
        itf_gestor = session.exec(select(User).where(User.employee_id == "ADM001")).first()

        if not operador or not itf_gestor:
            print("ERRO: Usuários OPE004 ou ADM001 não encontrados no banco.")
            sys.exit(1)

        # 2. Criar ou buscar equipamento de teste
        equip = session.exec(
            select(Equipment).where(Equipment.name == "Osciloscópio Digital Teste RF06")
        ).first()

        if not equip:
            equip = Equipment(
                name="Osciloscópio Digital Teste RF06",
                model="TBS1052B",
                manufacturer="Tektronix",
                sap_code="SAP-EQ-0099",
                equipment_type=EquipmentType.ELETRONICO,
                serial_number="TEK-990011",
                status="DISPONIVEL",
                location=EquipmentLocation.LAB_ELETRONICA,
                quantity=10,
                created_by_user_id=itf_gestor.id,
            )
            session.add(equip)
            session.commit()
            session.refresh(equip)

        estoque_inicial = equip.quantity

        # Teste 1: Criação de solicitação e geração de log de auditoria
        create_data = EquipmentRequestCreate(
            equipment_id=equip.id,
            requested_quantity=3,
            justification="Testes de bancada do módulo de potência",
        )

        req_read = create_equipment_requests(
            data=create_data,
            session=session,
            current_user=operador,
        )
        req_id = req_read["id"]
        print(f"1. Solicitação criada: ID {req_id}, Status: {req_read['status']}")
        assert req_read["status"] == EquipmentRequestStatus.PENDENTE

        # Verificar auditoria da criação
        trail = get_equipment_request_audit_trail(
            request_id=req_id,
            session=session,
            current_user=operador,
        )
        assert len(trail) >= 1
        assert trail[0].action == "CRIACAO"
        assert trail[0].to_status == EquipmentRequestStatus.PENDENTE.value
        print(f"   Log de auditoria registrado: Ação {trail[0].action}, Usuário: {trail[0].user_name}")

        # Teste 2: Aprovação pelo Gestor com justificativa (RF06)
        val_data = EquipmentRequestValidate(
            status=EquipmentRequestStatus.APROVADA,
            justification="Aprovado para uso no Laboratório de Eletrônica",
        )
        req_val = validate_equipment_request(
            request_id=req_id,
            data=val_data,
            session=session,
            current_user=itf_gestor,
        )
        assert req_val["status"] == EquipmentRequestStatus.APROVADA
        assert req_val["validated_by_user_id"] == itf_gestor.id
        assert req_val["validation_justification"] == "Aprovado para uso no Laboratório de Eletrônica"
        print(f"2. Solicitação aprovada com justificativa: {req_val['validation_justification']}")

        # Confirmar que aprovação NÃO baixa estoque prematuramente
        session.refresh(equip)
        assert equip.quantity == estoque_inicial
        print(f"   Estoque físico permanece inalterado após aprovação: {equip.quantity}")

        # Teste 3: Confirmação de retirada com baixa física atômica (RF07)
        req_with = withdraw_equipment_request(
            request_id=req_id,
            session=session,
            current_user=itf_gestor,
        )
        assert req_with["status"] == EquipmentRequestStatus.RETIRADO
        assert req_with["withdrawn_by_user_id"] == itf_gestor.id
        session.refresh(equip)
        assert equip.quantity == estoque_inicial - 3
        print(f"3. Retirada confirmada: Estoque debitado de {estoque_inicial} para {equip.quantity}")

        # Teste 4: Auditoria completa e cronológica (RF10)
        final_trail = get_equipment_request_audit_trail(
            request_id=req_id,
            session=session,
            current_user=operador,
        )
        acoes = [log.action for log in final_trail]
        print(f"4. Trilha de auditoria final (RF10): {acoes}")
        assert "CRIACAO" in acoes
        assert "APROVACAO" in acoes
        assert "RETIRADA" in acoes

        # Teste 5: Fluxo de Rejeição com justificativa do Gestor (RF06)
        rej_req = create_equipment_requests(
            data=EquipmentRequestCreate(
                equipment_id=equip.id,
                requested_quantity=1,
                justification="Uso pessoal em campo",
            ),
            session=session,
            current_user=operador,
        )
        rej_val = validate_equipment_request(
            request_id=rej_req["id"],
            data=EquipmentRequestValidate(
                status=EquipmentRequestStatus.REJEITADA,
                justification="Equipamento de bancada restrito ao laboratório",
            ),
            session=session,
            current_user=itf_gestor,
        )
        assert rej_val["status"] == EquipmentRequestStatus.REJEITADA
        assert rej_val["validation_justification"] == "Equipamento de bancada restrito ao laboratório"
        print(f"5. Rejeição com justificativa verificada: {rej_val['validation_justification']}")

    print("\nTODOS OS TESTES DE TRANSIÇÕES E AUDITORIA (RF06, RF07, RF10) PASSARAM COM SUCESSO!")


if __name__ == "__main__":
    run_tests()
